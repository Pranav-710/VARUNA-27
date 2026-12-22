<div align="center">

# VARUNA-27

**Team Drishti · SVNIT Surat · International Rover Challenge 2027**

Intel NUC · Ubuntu 24.04 · ROS 2 Jazzy · C++17 · Python · micro-ROS

[Build on Jazzy](docs/SETUP.md) · [NUC launch guide](docs/NUC.md) · [ROS interfaces](docs/ARCHITECTURE.md) · [Hardware](docs/HARDWARE.md) · [Backlog](docs/BACKLOG.md)

</div>

## Start here

This workspace combines the onboard NUC software from NOIR-26 with VARUNA-27’s drive, arm, camera and autonomy packages. Build from the repository root. Each package has one active copy under [src](src/).

| I want to… | Start with |
| --- | --- |
| Bring up one, two, three or five ESP32s | [NUC profiles and serial ports](docs/NUC.md) |
| Check the LD19, GPS or heading | [Sensor diagnostics](docs/NUC.md#sensor-diagnostics) |
| Trace joystick inputs to the drive and arm | [Controller mappings](docs/ARCHITECTURE.md#controller-mappings) |
| Work on the camera feeds or science display | [Camera server](src/py_pubsub/py_pubsub/camera_server.py) · [Dashboard](src/py_pubsub/py_pubsub/app.py) |
| Review earlier navigation approaches | [14 archived experiments](archive/noir-26/) |

## Build and check

With Jazzy, colcon and rosdep initialized, run these commands from a clean checkout.

```bash
source /opt/ros/jazzy/setup.bash
rosdep install --from-paths src --ignore-src --rosdistro jazzy -y \
  --skip-keys "micro_ros_agent ldlidar_stl_ros2"
colcon build --symlink-install
source install/local_setup.bash
python3 scripts/check_workspace.py
ros2 run py_pubsub esp32rst --dry-run
```

The [setup guide](docs/SETUP.md) covers the two external driver workspaces, optional OpenVINO runtime and tests. The dry run prints the selected port without opening it.

## Packages

| Package | Role on the rover |
| --- | --- |
| [cpp_pubsub](src/cpp_pubsub/) | Joystick mappings, RADO navigation, scan and GPS diagnostics |
| [py_pubsub](src/py_pubsub/) | Camera streams, marker detection, science dashboard, ESP32 reset |
| [my_launch](src/my_launch/launch/) | NUC and mission profiles, device selection, reset and agent startup |
| [openvino_cone_detection](src/openvino_cone_detection/) | Camera inference and cone coordinates, including the existing XML/BIN model pair |

## Integration status

The four packages build on Jazzy. Offline tests exercise joystick mappings, scan geometry, launch sequencing, synthetic camera frames, web routes and serial reset logic. End-to-end DDS communication, the physical port map, OpenVINO inference and rover motion still need bench verification.

**Choose one command publisher at a time.** Manual control and RADO share the drive and arm topics. Keep actuators isolated during bringup and review mappings with the firmware team before powered trials. No launch profile starts autonomous driving.

Keep this repository private while the team checks code, model and dataset redistribution rights.
