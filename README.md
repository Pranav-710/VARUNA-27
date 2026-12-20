<div align="center">

# VARUNA-27

**Interplanetary rover software workspace · IRC 2027**

ROS 2 &nbsp;·&nbsp; C++ &nbsp;·&nbsp; Python &nbsp;·&nbsp; micro-ROS &nbsp;·&nbsp; OpenVINO

[Setup](docs/SETUP.md) · [Architecture](docs/ARCHITECTURE.md) · [Hardware](docs/HARDWARE.md) · [Development backlog](docs/BACKLOG.md)

</div>

---

## Overview

VARUNA-27 is the software workspace for our IRC 2027 rover. It combines operator control, autonomous navigation, computer vision, camera streaming, and sensor telemetry in a modular ROS 2 architecture.

The repository currently contains the previous rover's software baseline. New firmware, electrical designs, and mission-specific updates will be integrated as the 2027 hardware comes together.

## System architecture

```mermaid
flowchart LR
    J[Gamepads] --> T[Teleoperation]
    S[GPS · IMU · LiDAR] --> N[Navigation]
    C[Camera] --> V[OpenVINO]
    V --> N
    T --> M["Motion commands"]
    N --> M
    M -. "Firmware interface" .-> H["Drive / arm controllers"]
    C --> D["Operator web interface"]
    E[Science sensors] --> D
```

Teleoperation and autonomous control currently share command topics. Use only one command owner at a time until arbitration and failsafes are implemented and tested. Dashed links indicate interfaces that still need firmware verification.

## Workspace

| ROS 2 package | Purpose |
| :--- | :--- |
| [`cpp_pubsub`](src/cpp_pubsub/) | Drive and arm teleoperation, GPS navigation, LiDAR obstacle handling |
| [`py_pubsub`](src/py_pubsub/) | Camera streaming, live sensor dashboard, ESP32 reset utilities |
| [`my_launch`](src/my_launch/) | Mission bringup, external drivers, joystick and micro-ROS processes |
| [`openvino_cone_detection`](src/openvino_cone_detection/) | Cone perception, model inference and detection messages |

## Getting started

From the workspace root on the team's ROS 2 Linux machine:

```bash
source /opt/ros/<distro>/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install
source install/setup.bash
```

Use the team's confirmed ROS distribution instead of `<distro>`. External drivers and Python dependencies still need verification. See the [setup guide](docs/SETUP.md) before launching hardware.

## Development priorities

- **Control:** verify command ownership, watchdogs, safe stop, joystick mapping and arm interfaces.
- **Bringup:** replace duplicated reset scripts; parameterize serial aliases and camera devices.
- **Perception:** validate cone detection, frame rates and model compatibility.
- **Hardware:** integrate and document the current rover's firmware, wiring and PCB files.

See the [development backlog](docs/BACKLOG.md) for specific tasks and acceptance criteria.

---

**Development status:** Inherited software baseline. Current-year hardware integration and full ROS 2 build are pending. The source-only CI check validates Python syntax and package XML, not rover behavior.

Keep the repository private until the team has verified code and model redistribution rights.
