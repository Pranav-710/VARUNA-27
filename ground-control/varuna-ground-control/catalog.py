"""VARUNA-27 main @ e4da386: source-derived command registry."""
SOURCE = "https://github.com/Pranav-710/VARUNA-27"
REVISION = "e4da386f0151cdde0cbd29adaf789b900f653876"
PORTS = {"lenovo": "2", "logi_1080p": "3", "asus_black": "6",
         "logi_720p": "7.2", "black": "6", "logiblack": "7.2"}
CAMERAS = {
    "idmo": ["lenovo", "logi_1080p", "asus_black", "logi_720p"],
    "abex": ["lenovo", "logi_1080p", "asus_black", "logi_720p"],
    "recon": ["lenovo", "logi_1080p", "asus_black", "logi_720p"],
    "auto": ["lenovo", "black", "logiblack"],
}
def svc(label, section, argv, note, **extra):
    return dict(label=label, section=section, argv=argv, note=note, **extra)
SERVICES = {
    **{f"esp{i}": svc(f"ESP32 {i:02}", "bridges",
        ["ros2","run","micro_ros_agent","micro_ros_agent","serial","--dev",f"/dev/esp{i}"],
        f"/dev/esp{i}", device=f"/dev/esp{i}") for i in range(1,6)},
    "gps": svc("NMEA GPS", "sensors", ["ros2","run","nmea_navsat_driver","nmea_serial_driver",
        "--ros-args","-p","port:=/dev/gps","-p","baud:=9600","-p","use_gnss:=true"],
        "/fix · 9600 baud", device="/dev/gps"),
    "lidar": svc("LD19 LiDAR", "sensors", ["ros2","launch","ldlidar_stl_ros2","ld19.launch.py"],
        "/ldlidar_node/scan or /scan"),
    "joy": svc("Dual gamepads", "sensors", ["ros2","launch","my_launch","joy2.launch.py"],
        "/joy1 · /joy2"),
    **{f"camera_{p}": svc(f"{label} video","vision",["ros2","run","py_pubsub",f"camfeed_{p}"],
         "MJPEG · TCP 5000", conflict="video", cameras=CAMERAS[p])
       for p,label in [("idmo","IDMO"),("abex","ABEX"),("recon","RECON"),("auto","AUTO")]},
    "detector": svc("OpenVINO cone detection","vision",["ros2","launch","openvino_cone_detection",
        "openvino_cone_detection.launch.py","device:=CPU","target_color:=all","show_visualization:=false"],
        "/cone_coordinates · USB port 3", conflict="detector"),
    "manual": svc("Manual drive + arm","controllers",["ros2","run","cpp_pubsub","2ps4"],
        "/cmd_vel1 · /cmd_vel2", motion=True, conflict="motion"),
    "abex_ctrl": svc("ABEX arm + stepper","controllers",["ros2","run","cpp_pubsub","ps4_abex"],
        "/cmd_vel1 · /cmd_vel2 · /stepper_cmd", motion=True, conflict="motion"),
    "auto_ctrl": svc("Autonomous navigation","controllers",["ros2","run","cpp_pubsub","rado_final"],
        "Cone class + GPS goal via stdin", motion=True, conflict="motion"),
}
AGENTS = [f"esp{i}" for i in range(1,6)]
PROFILES = {
    "idmo": dict(label="IDMO", subtitle="Instrument deployment & maintenance", controller="manual",
                 services=AGENTS+["joy","camera_idmo"], signals=["joy1","joy2"],
                 detail="Manual drive, arm operation and four camera streams."),
    "abex": dict(label="ABEX", subtitle="Astrobiology exploration", controller="abex_ctrl",
                 services=AGENTS+["joy","gps","camera_abex"], signals=["joy1","joy2","science","gps","heading"],
                 detail="Manual sampling and science telemetry; GPS and heading support the ABEx camera overlay."),
    "recon": dict(label="RADO RECON", subtitle="Reconnaissance", controller="manual",
                  services=AGENTS+["gps","lidar","joy","camera_recon"], signals=["gps","scan","joy1","joy2"],
                  detail="Scout the terrain, track GPS and visualize the LD19 scan."),
    "auto": dict(label="RADO AUTO", subtitle="Autonomous delivery", controller="auto_ctrl",
                 services=AGENTS+["gps","lidar","camera_auto","detector"], signals=["gps","rado_scan","heading","cones"],
                 detail="GPS goal, cone recognition and autonomous navigation."),
}
# The last three topics are optional external odometry/IMU integration, not VARUNA-27 launch outputs.
TOPICS = {
    "gps": "/fix", "heading": "/imu_data", "scan": "/scan", "rado_scan": "/ldlidar_node/scan",
    "cones": "/cone_coordinates", "science": "/sensor_data_live",
    "joy1": "/joy1", "joy2": "/joy2", "drive": "/cmd_vel1", "arm": "/cmd_vel2",
    "stepper": "/stepper_cmd", "odom": "/odom", "odom1": "/odom1", "imu": "/imu/data_raw",
}
CONE_CLASSES = {1:"Yellow",2:"Blue",3:"Orange",4:"Large orange",5:"Red",6:"Green",7:"Other",9:"Any class"}
DIAGNOSTICS = {
    "host": ["hostnamectl"],
    "usb": ["lsusb"],
    "devices": ["bash","-c","ls -l /dev/esp* /dev/gps /dev/video* /dev/serial/by-id/* 2>&1"],
    "disk": ["df","-h"],
    "packages": ["ros2","pkg","executables","cpp_pubsub"],
    "graph": ["ros2","topic","list","-t"],
    "workspace": ["git","status","--short","--branch"],
}

# These are actual repository launch entry points, not generated launch files.
# A running launch wrapper owns its components; this is not proof of node health.
for key, label, package, filename, owns, note, reset in [
    ("launch_joy","Dual gamepads","my_launch","joy2.launch.py",["joy"],"Two joystick nodes.",False),
    ("launch_idmo","IDMO","my_launch","idmo_launch.launch.py",AGENTS+["camera_idmo"],"Resets five boards, starts agents and camera. Reset scripts may exit with errors.",True),
    ("launch_abex","ABEX","my_launch","abex_launch.launch.py",AGENTS+["gps","camera_abex"],"Legacy science app references orion_ws; check the launch log and TCP 5002. Resets all five boards.",True),
    ("launch_sensors","RADO sensors","my_launch","rado_sensors.launch.py",AGENTS+["gps","lidar"],"Resets five boards; starts agents, LD19 and GPS.",True),
    ("launch_recon","RADO reconnaissance","my_launch","rado_recon.launch.py",["camera_recon"],"Recon camera process; GPS is external.",False),
    ("launch_auto","RADO perception","my_launch","rado_auto.launch.py",["camera_auto","detector"],"AUTO camera and OpenVINO cone detection.",False),
    ("launch_detector","Cone detection","openvino_cone_detection","openvino_cone_detection.launch.py",["detector"],"Standalone OpenVINO detector using source defaults.",False),
]:
    SERVICES[key]=svc(label,"launch",["ros2","launch",package,filename],note,owns=owns,reset_boards=reset,launch=True)
