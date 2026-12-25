# VARUNA-27

**IRC 2027 · Rover software for the Intel NUC**

[![Source checks on main](https://github.com/Pranav-710/VARUNA-27/actions/workflows/source-check.yml/badge.svg?branch=main)](https://github.com/Pranav-710/VARUNA-27/actions/workflows/source-check.yml)

[Setup](docs/SETUP.md) · [Launch profiles](docs/LAUNCH.md) · [Mission guide](docs/MISSIONS.md) · [Hardware](docs/HARDWARE.md) · [ROS interfaces](docs/ARCHITECTURE.md) · [Roadmap](docs/ROADMAP.md)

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

## Launching the tasks

After building the workspace, run the commands in **separate sourced terminals**, one command per terminal, in the order shown. In every terminal, source the ROS 2 Jazzy underlay, any required external driver overlays and the VARUNA install space as described in [Setup](docs/SETUP.md#build-and-verify). Keep actuator power isolated while checking the graph. The final controller command in each sequence can cause motion, so start it only after the hardware and stop checks pass.

### IDMO — instrument maintenance and deployment

```bash
ros2 launch my_launch joy2.launch.py
ros2 launch my_launch idmo_launch.launch.py
ros2 run cpp_pubsub 2ps4
```

Manual drive and arm control for panel operation, cache placement and reading deployment codes over the four-camera feed at port 5000. [IDMO task breakdown](docs/MISSIONS.md#idmo--instrument-deployment-and-maintenance-operation).

### ABEx — astrobiology expedition

```bash
ros2 launch my_launch joy2.launch.py
ros2 launch my_launch abex_launch.launch.py
ros2 run cpp_pubsub ps4_abex
```

Manual drive, arm, stepper and LED control. Use port 5000 for video and GPS/heading and port 5002 for science telemetry. The ABEX launch still uses an old `orion_ws` dashboard path. If that process fails, use the [dashboard workaround](docs/MISSIONS.md#abex-dashboard-workaround) before enabling motion. [ABEx task breakdown](docs/MISSIONS.md#abex--astrobiology-expedition).

### RADO — reconnaissance

```bash
ros2 launch my_launch joy2.launch.py
ros2 launch my_launch rado_sensors.launch.py
ros2 launch my_launch rado_recon.launch.py
ros2 run cpp_pubsub 2ps4
```

Manual survey and object handling with the four-camera view, GPS, heading source and LD19 stack. Save object photos and coordinates separately. [Reconnaissance task breakdown](docs/MISSIONS.md#reconnaissance).

### RADO — autonomous delivery

```bash
ros2 launch my_launch rado_sensors.launch.py
ros2 launch my_launch rado_auto.launch.py
ros2 run cpp_pubsub rado_final
```

If coming from Recon, **keep the already-running sensors launch**, stop the manual controller and gamepad launch, and stop the Recon camera server before launching Auto. Auto starts the three-camera server and cone detector only. The separate navigation executable prompts for a cone class, latitude and longitude, then begins navigation on sensor callbacks. Use the [handoff and readiness checks](docs/MISSIONS.md#autonomous-delivery) before running it. Confirm the judge-approved transition before autonomous operation; do not send commands during that mode. This is a development sequence, not proof of competition-ready autonomy.

RADO manual delivery, if declared to the judges, uses the Recon teleoperation stack, not a second controller. PIMA, BPP and the exhibition are assessment activities without dedicated launch files. The [mission guide](docs/MISSIONS.md) maps all these tasks to the current code and the IRC 2027 rulebook.

## Packages

| Package | What it contains |
| --- | --- |
| [`cpp_pubsub`](src/cpp_pubsub/) | C++ controllers for manual drive, arm control and GPS-guided cone approach |
| [`my_launch`](src/my_launch/launch/) | Six launch files for gamepads, cameras, sensors and serial agents |
| [`py_pubsub`](src/py_pubsub/) | Flask camera streams, the science dashboard and ESP32 reset scripts |
| [`openvino_cone_detection`](src/openvino_cone_detection/) | Cone detector, launch parameters and a paired OpenVINO XML/BIN model |

**RADO Auto starts the camera server and cone detector.** The navigation controller runs separately. Read the [launch limitations](docs/LAUNCH.md#before-a-hardware-launch) before using a mission profile.

The [NOIR-26 archive](archive/noir-26/README.md) preserves 14 earlier navigation experiments outside the active build. This workspace does not include board firmware, wiring drawings or PCB sources.
