# VARUNA-27

**IRC 2027 · Rover software for the Intel NUC**

[![Source checks on main](https://github.com/Pranav-710/VARUNA-27/actions/workflows/source-check.yml/badge.svg?branch=main)](https://github.com/Pranav-710/VARUNA-27/actions/workflows/source-check.yml)

[Setup](docs/SETUP.md) · [Launch profiles](docs/LAUNCH.md) · [Hardware](docs/HARDWARE.md) · [ROS interfaces](docs/ARCHITECTURE.md) · [Roadmap](docs/ROADMAP.md)

VARUNA-27 is the ROS 2 workspace for the IRC 2027 rover. The Intel NUC processes two gamepads, streams video to the operator and combines GPS, heading, LiDAR and cone detections for autonomous navigation. The five-board profiles use one micro-ROS agent per ESP32 over USB serial.

The team is bringing up the NOIR-26 software on **Ubuntu 24.04 and ROS 2 Jazzy**. The launch files and reset scripts now agree on `/dev/esp1` through `/dev/esp5`. Board assignments and end-to-end motion tests are still open.

## Start here

For a fresh checkout, run the same source check as GitHub Actions. It needs Git and Python 3 only.

```bash
git clone https://github.com/Pranav-710/VARUNA-27.git ~/varuna27_ws
cd ~/varuna27_ws
python3 scripts/check_workspace.py
```

The [source check](scripts/check_workspace.py) currently validates four ROS manifests and parses 30 Python files. For the ROS build, follow the [Jazzy setup guide](docs/SETUP.md). If the NUC already has a checkout, [check its remotes](docs/SETUP.md#existing-nuc-checkout) first.

## How the rover receives commands

```mermaid
flowchart LR
    Pads["Two gamepads"] --> Manual["2ps4 or ps4_abex"]
    Sensors["GPS · heading · LD19"] --> Auto["rado_final"]
    Camera["USB camera"] --> Vision["OpenVINO detector"]
    Vision -->|cone coordinates| Auto
    Manual --> Drive["/cmd_vel1 · drive"]
    Manual --> Arm["/cmd_vel2 · arm"]
    Auto --> Drive
    Auto --> Arm
```

> [!WARNING]
> Run only one motion controller at a time. Both teleoperation programs and `rado_final` publish to the same drive and arm topics. Keep actuators isolated during initial checks.

## Choose a task

| Task | Where to start |
| --- | --- |
| Check the two gamepads | [Joystick launch and topic checks](docs/LAUNCH.md#gamepads) |
| Identify an ESP32, GPS receiver or camera | [NUC port map](docs/HARDWARE.md) |
| Start a camera feed or inspect the cone detector | [Camera and perception profiles](docs/LAUNCH.md#cameras-and-cone-detection) |
| Trace a missing heading, scan or science reading | [ROS topic reference](docs/ARCHITECTURE.md#topic-reference) |
| Pick the next bench test | [Development roadmap](docs/ROADMAP.md) |

## Packages

| Package | What it contains |
| --- | --- |
| [`cpp_pubsub`](src/cpp_pubsub/) | C++ controllers for manual drive, arm control and GPS-guided cone approach |
| [`my_launch`](src/my_launch/launch/) | Six launch files for gamepads, cameras, sensors and serial agents |
| [`py_pubsub`](src/py_pubsub/) | Flask camera streams, the science dashboard and ESP32 reset scripts |
| [`openvino_cone_detection`](src/openvino_cone_detection/) | Cone detector, launch parameters and a paired OpenVINO XML/BIN model |

**RADO Auto starts the camera server and cone detector.** The navigation controller runs separately. Read the [launch limitations](docs/LAUNCH.md#before-a-hardware-launch) before using a mission profile.

The [NOIR-26 archive](archive/noir-26/README.md) preserves 14 earlier navigation experiments outside the active build. The [firmware inventory](firmware/README.md) contains historical candidate sketches for review. Final board assignments still need confirmation. Wiring drawings and PCB sources are not included.
