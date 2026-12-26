# Source integration audit

Reference: [VARUNA-27 main at e4da386](https://github.com/Pranav-710/VARUNA-27/tree/e4da386f0151cdde0cbd29adaf789b900f653876). The GitHub comparison with the previous reference shows only README and mission/launch documentation changes, not ROS source changes. The source files were also inspected directly. This is a static integration check, not field validation.

| Dashboard mapping | Source evidence |
| --- | --- |
| Six my_launch profiles, plus the detector's own launch | `src/my_launch/launch/`, `src/my_launch/setup.py`, `src/openvino_cone_detection/launch/openvino_cone_detection.launch.py` |
| Five agents use /dev/esp1 through /dev/esp5; reset wrappers have serial side effects and may fail at the missing main entry point | IDMO, ABEx and RADO sensors launch files; `src/py_pubsub/setup.py` and esp32_rst modules |
| NMEA GPS alias /dev/gps, 9600 baud, use_gnss true | ABEx and RADO sensors launch files |
| LD19 launch; rado_final specifically subscribes to /ldlidar_node/scan | RADO sensors launch and `src/cpp_pubsub/src/rado_final.cpp` |
| Gamepad device IDs 0/1 remap joy to /joy1 and /joy2 | `joy2.launch.py` |
| Controller executables 2ps4, ps4_abex, rado_final | `src/cpp_pubsub/CMakeLists.txt` |
| Manual controllers subscribe Joy, publish Twist on /cmd_vel1 and /cmd_vel2; ABEx adds Int8 /stepper_cmd | ps4_combined.cpp and ps4_abex.cpp |
| RADO input order cone class, latitude, longitude; classes 1–7 and 9; /fix NavSatFix, /imu_data Int32, LD19 LaserScan, /cone_coordinates Float32MultiArray | rado_final.cpp |
| Detector output quadruplets index, center x, center y, class; four zeros means no detection | openvino_cone_detection_node.py |
| Camera servers on TCP 5000, /video/<camera_name>; ports 2,3,6,7.2, with port 3 reserved for detector in AUTO | camfeed_* modules and detector launch |
| Science array first 11 values: MQ135, temperature, humidity, pressure, soil moisture, soil temperature, conductivity, pH, N, P, K | `src/py_pubsub/py_pubsub/app.py`; display units follow its template but require firmware verification |
| ABEx GPS and heading overlay; recon and auto camera GPS only | camfeed_abex.py, camfeed_recon.py, camfeed_auto.py |
| Mission labels and operator sequence | `docs/MISSIONS.md` and `docs/LAUNCH.md` |

## Corrections in this revision

- IDMO is Instrument Deployment and Maintenance Operation. ABEx mission telemetry includes heading for the camera overlay; Recon does not require heading in its source controller or camera node.
- Preparing a stack accounts for direct launch wrappers without duplicating their component processes. A wrapper does not establish child health.
- Short and non-finite science arrays are treated as invalid. No placeholder gas concentrations are reported as measured values.
- The generic topic monitor discovers names and message types dynamically; it does not assume all ROS topics originate in VARUNA. /scan, /odom, /odom1 and /imu/data_raw may come from external integration workspaces. Only /ldlidar_node/scan is the scan input in rado_final.
- The 32-topic monitor remains read-only, best-effort, with bounded previews. Received-message rate is local to the sampler, not a guarantee of producer frequency or firmware health.

## Still requires live verification

Installed ROS driver versions and aliases, the physically fitted gamepad/boards/cameras, firmware publication and receiver fail-safes, sensor calibration, ROS DDS/QoS compatibility, real SSH/network performance and physical stop operation. The original launch files retain their documented legacy ABEx path, reset behavior, and camera binding. No repository code or rover hardware was changed or actuated during this audit.
