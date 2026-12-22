# ROS 2 interfaces

The NUC runs the drivers, mission processes and serial agents. The operator can run joystick publishers on a separate machine with a matching ROS domain. Firmware, port assignments and actual motor scaling still need verification.

```mermaid
flowchart TD
    J[Operator gamepads] --> T[Selected teleop node]
    S[GNSS, heading and LD19] --> N[RADO navigation]
    C[Camera] --> V[OpenVINO detector]
    V -->|/cone_coordinates| N
    T --> D["/cmd_vel1 · drive"]
    T --> A["/cmd_vel2 · arm"]
    N --> D
    N --> A
    D --> M[Serial micro-ROS agents]
    A --> M
    M --> B[ESP32 firmware]
```

The diagram shows alternative publishers. There is no command multiplexer. Check both command topics with `ros2 topic info -v` and allow only one command owner. The standalone `rado_final` executable prompts for cone class and goal coordinates. No launch profile starts it.

## Controller mappings

The [mapping functions](../src/cpp_pubsub/src/joystick.hpp) keep the two arm layouts separate. All controllers use drive axis 1 for `linear.x` and axis 3 for `angular.z`. These are normalized stick values. Validate scaling and signs at the receiver.

| Executable | Input | Arm behavior |
| --- | --- | --- |
| `ps4` | `/joy` | Drive only |
| `2ps4` | `/joy1`, `/joy2` | Existing VARUNA profile. With buttons 0–3 released, axis 1 gives linear x and negative axis 3 gives angular z. Buttons 0–3 route axis 1 to linear y, linear z, angular x and angular y respectively. |
| `nuc_2ps4` | `/joy1`, `/joy2` | NUC profile. Arm axes 1, 4, 7, 6 give linear x, y, z and angular x. Buttons 3/1 give angular y of −1/+1. Buttons 0/2 give angular z of −0.15/+0.15. |
| `ps4_abex` | `/joy1`, `/joy2` | Buttons 3/1 send −1/+1 and buttons 2/0 send +10/−10 on `/stepper_cmd`. The firmware must define stop and timeout behavior. |

Short arrays and invalid required axes produce neutral Twist messages. A disconnected gamepad can stop publishing entirely. Verify a receiver-side timeout independently.

## Topic register

| Topic | ROS type | Data path |
| --- | --- | --- |
| `/joy`, `/joy1`, `/joy2` | sensor_msgs/msg/Joy | Gamepads to the selected teleop node |
| `/cmd_vel1`, `/cmd_vel2` | geometry_msgs/msg/Twist | Drive and arm commands to firmware |
| `/stepper_cmd` | std_msgs/msg/Int8 | ABEX stepper and LED commands |
| `/scan` | sensor_msgs/msg/LaserScan | LD19 to RADO and lidarmin |
| `/fix` | sensor_msgs/msg/NavSatFix | GNSS to RADO, diagnostics and camera overlays |
| `/imu_data` | std_msgs/msg/Int32 | Heading in degrees to RADO, diagnostics and ABEX |
| `/gps_data` | geometry_msgs/msg/Twist | Diagnostic linear x, y and z hold latitude, longitude and heading |
| `/cone_coordinates` | std_msgs/msg/Float32MultiArray | Repeating index, center x, center y and class ID. Four zeros indicate no detection. |
| `/sensor_data_live` | std_msgs/msg/Float32MultiArray | Science packet to the ABEX dashboard |
| `/camera1/image_compressed` through `/camera3/image_compressed` | sensor_msgs/msg/CompressedImage | campub JPEG streams to camsub |

Class IDs 1–7 represent yellow, blue, orange, large orange, red, green and other. Science fields 0–10 are MQ135 raw value, temperature, humidity, pressure, soil moisture, soil temperature, conductivity, pH, nitrogen, phosphorus and potassium. Confirm units with firmware.

## Scan assumptions and timing

The [scan helper](../src/cpp_pubsub/src/scan.hpp) accepts signed angles and full revolutions. It rejects invalid ranges and normalizes angles around zero. Navigation uses the forward half-plane within ±90° of laser +x, with positive bearings on the left. Confirm the physical mount and scan direction before use. The diagnostic minimum uses every bearing.

RADO evaluates navigation on each GPS callback. An invalid fix, a missing forward return, or an IMU or scan receipt older than one second causes a zero drive command at that callback. This check does not run when GPS stops. The existing drop sequence also advances on GPS callbacks. Treat loss of GPS, actuator limits and independent stop handling as open [bench checks](BACKLOG.md).
