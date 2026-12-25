# VARUNA-27

**IRC 2027 · Rover software for the Intel NUC**

[![Source checks on main](https://github.com/Pranav-710/VARUNA-27/actions/workflows/source-check.yml/badge.svg?branch=main)](https://github.com/Pranav-710/VARUNA-27/actions/workflows/source-check.yml)

[Setup](docs/SETUP.md) · [Launch profiles](docs/LAUNCH.md) · [Missions](docs/MISSIONS.md) · [Competition rules](docs/COMPETITION.md) · [Hardware](docs/HARDWARE.md) · [ROS interfaces](docs/ARCHITECTURE.md) · [Roadmap](docs/ROADMAP.md)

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

## IRC 2027 missions

| Mission | Finals allocation | Control |
| :--- | ---: | :--- |
| [IDMO](#idmo--instrument-maintenance-and-deployment) | 250 pts | Manual drive and arm |
| [ABEx](#abex--astrobiology-expedition) | 300 pts | Manual drive and science |
| [RADO](#rado--reconnaissance) | 250 pts | Reconnaissance + delivery |

The three mission allocations total 800 of the 1,000 finals points. PIMA, BPP and the exhibition account for the remaining 200. See [competition rules and scoring](docs/COMPETITION.md) and the [mission guide](docs/MISSIONS.md) for the individual tasks.

## Workspace reference

| Task | Where to start |
| --- | --- |
| Check the two gamepads | [Joystick launch and topic checks](docs/LAUNCH.md#gamepads) |
| Identify an ESP32, GPS receiver or camera | [NUC port map](docs/HARDWARE.md) |
| Start a camera feed or inspect the cone detector | [Camera and perception profiles](docs/LAUNCH.md#cameras-and-cone-detection) |
| Trace a missing heading, scan or science reading | [ROS topic reference](docs/ARCHITECTURE.md#topic-reference) |
| Review outstanding integration work | [Development roadmap](docs/ROADMAP.md) |

## Launching the tasks

Use this terminal plan on the NUC after completing [workspace setup](docs/SETUP.md#build-and-verify). Open one terminal per row. Source ROS 2 Jazzy, the required external drivers and the VARUNA overlay in **each** terminal. Start the processes from top to bottom and leave them running. The names below are terminal labels, not ROS node names.

> [!IMPORTANT]
> Start the motion controller last, after checking the board connections, input data, stop mechanism and publisher ownership with motion isolated. Only one controller may publish drive and arm commands.

### IDMO — instrument maintenance and deployment

**Mode:** Manual · **Interface:** Video on port 5000

| Console | Command | Function |
| :--- | :--- | :--- |
| `T1` Input | `ros2 launch my_launch joy2.launch.py` | Read both gamepads |
| `T2` Rover | `ros2 launch my_launch idmo_launch.launch.py` | Reset boards, connect agents, stream cameras |
| `T3` Control | `ros2 run cpp_pubsub 2ps4` | Drive and manipulate |

Expected interfaces: `/joy1`, `/joy2`, `/cmd_vel1`, `/cmd_vel2`. The camera view supports panel operation, cache placement and manual reading of the deployment code.

[IDMO objectives and controls](docs/MISSIONS.md#idmo--instrument-deployment-and-maintenance-operation)

### ABEx — astrobiology expedition

**Mode:** Manual · **Interfaces:** Video on port 5000, science on port 5002

| Console | Command | Function |
| :--- | :--- | :--- |
| `T1` Input | `ros2 launch my_launch joy2.launch.py` | Read both gamepads |
| `T2` Science | `ros2 launch my_launch abex_launch.launch.py` | Connect agents, GPS, cameras and science dashboard |
| `T3` Control | `ros2 run cpp_pubsub ps4_abex` | Drive, arm, stepper and LED |

In addition to the manual control interfaces, check `/stepper_cmd`, `/fix`, `/imu_data` and `/sensor_data_live`. The current launch still refers to a legacy dashboard path; follow the [dashboard workaround](docs/MISSIONS.md#abex-dashboard-workaround) if necessary.

[ABEx science workflow and controls](docs/MISSIONS.md#abex--astrobiology-expedition)

### RADO — reconnaissance

**Mode:** Manual · **Interface:** Four-camera view with GPS on port 5000

| Console | Command | Function |
| :--- | :--- | :--- |
| `T1` Input | `ros2 launch my_launch joy2.launch.py` | Read both gamepads |
| `T2` Sensors | `ros2 launch my_launch rado_sensors.launch.py` | Connect agents, GPS and LD19 |
| `T3` View | `ros2 launch my_launch rado_recon.launch.py` | Stream cameras and GPS |
| `T4` Control | `ros2 run cpp_pubsub 2ps4` | Survey, drive and manipulate |

Record object photographs and locations separately during reconnaissance. Use the same stack for manual delivery if that mode has been declared.

[Reconnaissance and object handling](docs/MISSIONS.md#reconnaissance)

### RADO — autonomous delivery

**Mode:** Autonomous · **Interface:** Three-camera view on port 5000 and cone detection

| Console | Command | Function |
| :--- | :--- | :--- |
| `T1` Sensors | `ros2 launch my_launch rado_sensors.launch.py` | Connect agents, GPS and LD19 |
| `T2` Perception | `ros2 launch my_launch rado_auto.launch.py` | Stream cameras and run OpenVINO |
| `T3` Navigation | `ros2 run cpp_pubsub rado_final` | Navigate to one GPS goal, align and drop |

For a transition from Recon, retain the already-running sensors console. Stop teleoperation, gamepads and the Recon camera server before starting the Auto view; do not reset the boards or start duplicate agents. The interactive navigation controller begins processing sensor callbacks after a cone class, latitude and longitude are entered. Follow the [handoff procedure](docs/MISSIONS.md#autonomous-delivery) and confirm the judge-approved start. No commands may be transmitted during autonomous delivery. Hardware readiness still requires team verification.

[Autonomous controller and delivery logic](docs/MISSIONS.md#controller-sequence)

PIMA, BPP and the exhibition do not use dedicated ROS launch files. See [off-field assessments](docs/MISSIONS.md#pima-bpp-and-exhibition).

## Packages

| Package | What it contains |
| --- | --- |
| [`cpp_pubsub`](src/cpp_pubsub/) | C++ controllers for manual drive, arm control and GPS-guided cone approach |
| [`my_launch`](src/my_launch/launch/) | Six launch files for gamepads, cameras, sensors and serial agents |
| [`py_pubsub`](src/py_pubsub/) | Flask camera streams, the science dashboard and ESP32 reset scripts |
| [`openvino_cone_detection`](src/openvino_cone_detection/) | Cone detector, launch parameters and a paired OpenVINO XML/BIN model |

**RADO Auto starts the camera server and cone detector.** The navigation controller runs separately. Read the [launch limitations](docs/LAUNCH.md#before-a-hardware-launch) before using a mission profile.

## Repository scope

`main` contains the active NUC workspace and source-backed documentation. Navigation prototypes, unreviewed firmware and experimental results are kept out of this branch. The workspace does not include board firmware, wiring drawings or PCB sources.
