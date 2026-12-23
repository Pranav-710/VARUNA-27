# ROS 2 architecture

[Overview](../README.md) · [Launch profiles](LAUNCH.md) · [Hardware](HARDWARE.md) · [Roadmap](ROADMAP.md)

The NUC has three main jobs. It translates gamepad inputs into commands, combines sensor and vision data for autonomous control, and serves camera and science views to the operator. The ESP32 firmware sits outside this repository, so the command descriptions below stop at the ROS interface.

## Topic reference

Names are shown at the root namespace. The detector publishes relative `cone_coordinates` and the science dashboard subscribes to relative `sensor_data_live`. Their resolved names change if you put those nodes in another namespace.

| Topic | ROS message type | Publisher | Consumer |
| --- | --- | --- | --- |
| `/joy1`, `/joy2` | `sensor_msgs/msg/Joy` | `joy_node1`, `joy_node2` | Selected teleop controller |
| `/cmd_vel1` | `geometry_msgs/msg/Twist` | Teleop or `rado_final` | Drive interface |
| `/cmd_vel2` | `geometry_msgs/msg/Twist` | Teleop or `rado_final` | Arm interface |
| `/stepper_cmd` | `std_msgs/msg/Int8` | `ps4_abex` | Stepper and LED interface |
| `/fix` | `sensor_msgs/msg/NavSatFix` | NMEA GPS driver | RADO, ABEX, Auto and Recon |
| `/imu_data` | `std_msgs/msg/Int32` | External heading source | RADO and ABEX |
| `/ldlidar_node/scan` | `sensor_msgs/msg/LaserScan` | LD19 driver if configured to match | RADO |
| `/cone_coordinates` | `std_msgs/msg/Float32MultiArray` | OpenVINO detector | RADO |
| `/sensor_data_live` | `std_msgs/msg/Float32MultiArray` | External science publisher | Flask science dashboard |

The local controllers use queue depth 10. Check `ros2 topic info /fix --verbose` and the equivalent command for each sensor. Match the message type, reliability and durability at both endpoints. Confirm that samples actually arrive with `ros2 topic hz /fix`.

## Manual control

The [CMake targets](../src/cpp_pubsub/CMakeLists.txt) install two teleop executables. Both use the ROS node name `dual_ps4_node`. Run one controller at a time and use the executable name in the process list to distinguish the two.

- **Drive pad** — Both programs copy `/joy1` axis 1 to `linear.x` and axis 3 to `angular.z` on `/cmd_vel1`. The code uses raw axes. Confirm physical scaling at the receiver.
- **Arm pad** — With buttons 0–3 released, both copy `/joy2` axis 1 to `linear.x` and negate axis 3 for `angular.z` on `/cmd_vel2`.
- **Modified arm inputs** — The same buttons have different meanings in each executable.

| Button index | [`2ps4`](../src/cpp_pubsub/src/ps4_combined.cpp) routes axis 1 to | [`ps4_abex`](../src/cpp_pubsub/src/ps4_abex.cpp) sends on `/stepper_cmd` |
| --- | --- | --- |
| 0 | `linear.y` | `-10` LED off |
| 1 | `linear.z` | `+1` stepper direction |
| 2 | `angular.x` | `+10` LED on |
| 3 | `angular.y` | `-1` stepper direction |

ABEX checks buttons in the order 3, 1, 2, 0. It does not send a stepper stop message on release. Neither controller checks array bounds before indexing. Receiver timeouts and stop behavior need bench verification.

## Autonomous control

[`rado_final`](../src/cpp_pubsub/src/rado_final.cpp) starts the `gps_controller_cin` node. It asks for a cone class, goal latitude and goal longitude before creating its subscriptions. An unanswered prompt can explain why the expected subscriptions are missing.

```mermaid
flowchart LR
    Goal["Navigate to GPS goal"] -->|Under 1 m| Search["Find cone"]
    Search -->|Target detected| Align["Align"]
    Align -->|Centered| Approach["Approach"]
    Approach -->|At most 0.5 m| Drop["Drop object"]
    Align -->|Target lost| Search
    Approach -->|Target lost| Search
```

The GPS callback converts the fix to UTM coordinates and advances both navigation and the arm sequence. The heading input is an integer in degrees. The code converts it to radians. Verify the sensor's zero direction and sign.

The LiDAR callback splits the incoming range array into two halves. The stop condition uses the minimum measured range, so a nearby obstacle can satisfy it even when that return is unrelated to the cone. The diagram shows thresholds from the source. Stopping performance still needs measurement. Loss of GPS callbacks can also stall the arm sequence.

## Cone detections

The [OpenVINO node](../src/openvino_cone_detection/openvino_cone_detection/openvino_cone_detection_node.py) sends one group of four floats per detection in the order `[index, center_x_px, center_y_px, class_id]`. Indexing restarts at 1 for each frame. A single group of four zeros signals no detection.

| Class ID | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Label | yellow | blue | orange | large_orange | red | green | others |

For example, `[1, 314, 286, 3, 2, 501, 310, 2]` represents an orange cone and a blue cone. If both classes are allowed, RADO picks the orange cone because its center is closer to x = 320. The controller assumes a 640-pixel width. A change in camera geometry needs a corresponding alignment check. Menu option 9 accepts all seven classes.

## Science telemetry

The [science dashboard](../src/py_pubsub/py_pubsub/app.py) reads the first 11 elements of a message with at least 11 values.

| Array positions | Fields in order |
| --- | --- |
| 0 | MQ135 raw reading |
| 1–3 | Temperature, humidity, pressure |
| 4–7 | Soil moisture, soil temperature, conductivity, pH |
| 8–10 | Nitrogen, phosphorus, potassium |

The callback updates the connection timestamp before checking the array length. A recent timestamp can therefore coexist with stale displayed values. Compare `/sensor_data_live` with the dashboard's `/api/raw` response. Confirm units with the firmware team and treat derived gas values as uncalibrated.
