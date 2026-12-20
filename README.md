# VARUNA-27

ROS 2 software workspace for the IRC 2027 rover. This repository starts with the inherited rover software from the previous competition cycle; the team will progressively integrate new hardware, firmware, and mission features.

> **Development baseline:** The mechanical assembly and remaining source files are not yet complete. The inherited code has not been validated on this year's rover. Do not treat a successful build as a successful hardware test.

## Packages

| Package | Responsibility |
| --- | --- |
| [cpp_pubsub](src/cpp_pubsub/) | Dual-gamepad drive and arm command generation; GPS, heading, LiDAR and cone-based autonomous controller |
| [py_pubsub](src/py_pubsub/) | Camera web streams, sensor dashboard and ESP32 serial reset scripts |
| [my_launch](src/my_launch/) | Mission-specific launch profiles, joystick inputs and serial/sensor bringup |
| [openvino_cone_detection](src/openvino_cone_detection/) | OpenVINO cone detection, model files and ROS 2 detection output |

## Getting started

On the team's ROS 2 Linux machine, from the repository root:

```bash
source /opt/ros/<confirmed-distro>/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon list
colcon build --symlink-install
source install/setup.bash
```

Replace the distribution placeholder with the team-approved installation. The legacy manifests are incomplete; see the [setup guide](docs/SETUP.md) for dependencies requiring confirmation. Start with software-only inspection and bench tests before enabling actuators.

## Engineering documentation

- [Setup and dependencies](docs/SETUP.md)
- [Software architecture and launch profiles](docs/ARCHITECTURE.md)
- [ROS 2 interfaces](docs/ROS2_INTERFACE.md)
- [Hardware inventory](docs/HARDWARE.md) and [wiring register](docs/WIRING.md)
- [Subsystem test checklist](docs/TESTING.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Prioritized improvement backlog](docs/BACKLOG.md)
- [Contribution workflow](CONTRIBUTING.md) and [change history](CHANGELOG.md)

## Repository policy

Keep experimental changes on short-lived branches, log the tests performed, and never commit credentials or generated build directories. The cone model is inherited; confirm its training-data, model and redistribution rights before making this repository public. Repository-wide licensing remains a team decision.
