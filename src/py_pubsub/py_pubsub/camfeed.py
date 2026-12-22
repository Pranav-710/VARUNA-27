"""Publish JPEG streams from the NUC USB cameras."""

import cv2
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage


class MultiCameraPublisher(Node):

    def __init__(self):
        super().__init__('multi_camera_publisher')
        fps = self.declare_parameter('fps', 20).value
        width = self.declare_parameter('frame_width', 320).value
        height = self.declare_parameter('frame_height', 240).value
        self.quality = self.declare_parameter('jpeg_quality', 60).value
        indices = self.declare_parameter('camera_indices', [0, 2, 4]).value
        if min(fps, width, height) <= 0 or not 0 <= self.quality <= 100:
            raise ValueError('Invalid camera dimensions, FPS or JPEG quality')
        self.streams = []
        for number, index in enumerate(indices, start=1):
            cap = cv2.VideoCapture(index)
            if not cap.isOpened():
                self.get_logger().warning(f'Cannot open /dev/video{index}')
                cap.release()
                continue
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
            cap.set(cv2.CAP_PROP_FPS, fps)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            topic = f'camera{number}/image_compressed'
            pub = self.create_publisher(CompressedImage, topic, qos_profile_sensor_data)
            self.streams.append((cap, pub))
        if not self.streams:
            raise RuntimeError('No requested cameras could be opened')
        self.create_timer(1.0 / fps, self.publish_frames)

    def publish_frames(self):
        for cap, pub in self.streams:
            ok, frame = cap.read()
            if not ok:
                continue
            ok, data = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
            if ok:
                msg = CompressedImage(format='jpeg', data=data.tobytes())
                msg.header.stamp = self.get_clock().now().to_msg()
                pub.publish(msg)

    def destroy_node(self):
        for cap, _ in self.streams:
            cap.release()
        return super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    try:
        node = MultiCameraPublisher()
        try:
            rclpy.spin(node)
        finally:
            node.destroy_node()
    finally:
        rclpy.try_shutdown()
