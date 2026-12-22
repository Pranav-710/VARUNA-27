"""Share USB capture and MJPEG streaming across NUC and mission profiles."""

import math
import os
import threading

from ament_index_python.packages import get_package_share_directory
import cv2
from flask import Flask, jsonify, render_template, request, Response
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import NavSatFix
from std_msgs.msg import Int32


PORTS = {'lenovo': '2', 'logitech': '3', 'black': '6', 'logiblack': '7.2'}
LABELS = {'lenovo': 'Lenovo Camera', 'logitech': 'Logitech Camera',
          'black': 'Black Camera', 'logiblack': 'Logitech C270'}


def devices(profile):
    if profile == 'final':
        return {str(i): i for i in (0, 2)}
    prefix = '/dev/v4l/by-path/pci-0000:00:14.0-usb-0:'
    return {
        name: os.getenv(f'VARUNA_CAMERA_{name.upper()}', f'{prefix}{port}:1.0-video-index0')
        for name, port in PORTS.items()
        if profile != 'auto' or name != 'logitech'  # Reserved for cone detection.
    }


def clean(value):
    return float(value) if math.isfinite(value) else None


def fix_data(msg):
    return {
        'latitude': clean(msg.latitude),
        'longitude': clean(msg.longitude),
        'altitude': clean(msg.altitude),
        'position_covariance': [clean(v) for v in msg.position_covariance],
        'position_covariance_type': msg.position_covariance_type,
        'status': 'Active' if msg.status.status >= 0 else 'No fix'
    }


def overlay(frame, gps, yaw):
    height = min(frame.shape[0], frame.shape[1] // 3)
    start = (frame.shape[0] - height) // 2
    frame = frame[start:start + height, :]
    compass = ('N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW')
    direction = compass[int((yaw + 22.5) // 45) % 8]
    lines = [f'Yaw: {yaw} degrees ({direction})']
    for key, label, digits in [('latitude', 'Lat', 6), ('longitude', 'Lon', 6),
                               ('altitude', 'Alt (m)', 2)]:
        value = gps[key]
        lines.append(f'{label}: {value:.{digits}f}' if value is not None else f'{label}: --')
    for i, line in enumerate(lines, 1):
        for thickness, color in [(3, (0, 0, 0)), (1, (255, 255, 255))]:
            cv2.putText(frame, line, (10, 30 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                        color, thickness)
    return frame


def create_app(profile, cameras, state):
    path = get_package_share_directory('py_pubsub') + '/templates'
    app = Flask(__name__, template_folder=path)
    locks = {name: threading.Lock() for name in cameras}

    @app.route('/')
    def index():
        template = 'recon' if profile == 'auto' else profile
        return render_template(template + '.html', cam_names=list(cameras),
                               cam_ids=list(cameras), descriptions=LABELS)

    def frames(name):
        while True:
            with locks[name]:
                ok, frame = cameras[name].read()
            if not ok:
                return
            if name == 'lenovo' and state['overlay']:
                frame = overlay(frame, state['gps'], state['yaw'])
            ok, data = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 40])
            if ok:
                yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' +
                       data.tobytes() + b'\r\n')

    @app.route('/video/<name>')
    def video(name):
        if name not in cameras:
            return 'Camera not found', 404
        return Response(frames(name), mimetype='multipart/x-mixed-replace; boundary=frame')

    @app.route('/gps_data')
    def gps_data():
        return jsonify(state['gps'])

    @app.route('/imu_data')
    def imu_data():
        return jsonify(value=state['yaw'])

    @app.route('/toggle_overlay', methods=['POST'])
    def toggle_overlay():
        state['overlay'] = bool(request.get_json().get('enabled', False))
        return jsonify(success=True, enabled=state['overlay'])

    return app


def serve(profile):
    cameras = {}
    state = {'gps': {'latitude': None, 'longitude': None, 'altitude': None,
                     'position_covariance': [None] * 9, 'position_covariance_type': 0,
                     'status': 'No Data'}, 'yaw': 0, 'overlay': False}
    node = None
    thread = None
    try:
        for name, path in devices(profile).items():
            cap = cv2.VideoCapture(path)
            if not cap.isOpened():
                cap.release()
                print(f'Camera {name} unavailable at {path}')
                continue
            cameras[name] = cap
            width, height, fps = (320, 240, 20) if profile == 'final' else (640, 480, 30)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            cap.set(cv2.CAP_PROP_FPS, fps)

        if profile in ('abex', 'auto', 'recon'):
            rclpy.init()
            node = rclpy.create_node(f'{profile}_camera_telemetry')
            node.create_subscription(NavSatFix, '/fix',
                                     lambda msg: state.update(gps=fix_data(msg)),
                                     qos_profile_sensor_data)
            if profile == 'abex':
                node.create_subscription(Int32, '/imu_data',
                                         lambda msg: state.update(yaw=msg.data),
                                         qos_profile_sensor_data)
            thread = threading.Thread(target=rclpy.spin, args=(node,), daemon=True)
            thread.start()
        app = create_app(profile, cameras, state)
        app.run(host='0.0.0.0', port=5000, debug=False, threaded=True, use_reloader=False)
    finally:
        for cap in cameras.values():
            cap.release()
        if node is not None:
            rclpy.try_shutdown()
            if thread is not None:
                thread.join(timeout=2)
            node.destroy_node()
