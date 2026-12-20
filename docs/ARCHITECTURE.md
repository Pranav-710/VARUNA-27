# Architecture & ROS 2 interfaces

This guide describes the inherited source, not a verified 2027 deployment. The external drivers and controller firmware are not all included in the repository.

## Control and perception

- `2ps4` and `ps4_abex` are alternate dual-gamepad controllers. Both publish drive and arm commands; ABEX additionally sends stepper/LED commands.
- `rado_final` reads GPS goal and cone class through a terminal prompt, then uses a state machine for navigation, cone search/approach, alignment, final approach and object drop.
- The OpenVINO perception node captures camera frames and publishes cone coordinates. Dashboard and camera servers expose operator views.
- There is no verified command multiplexer. Do not operate manual and autonomous motion publishers together.

## Topic register

| Topic | Type | Publisher → subscriber |
| --- | --- | --- |
| `/joy1`, `/joy2` | sensor_msgs/msg/Joy | joy node → teleop |
| `/cmd_vel1` | geometry_msgs/msg/Twist | teleop or RADO → drive firmware (TBD) |
| `/cmd_vel2` | geometry_msgs/msg/Twist | teleop or RADO → arm firmware (TBD) |
| `/stepper_cmd` | std_msgs/msg/Int8 | ABEX teleop → firmware (TBD) |
| `/fix` | sensor_msgs/msg/NavSatFix | GPS driver → RADO, camera dashboard |
| `/imu_data` | std_msgs/msg/Int32 | IMU publisher (TBD) → RADO, ABEX dashboard |
| `/ldlidar_node/scan` | sensor_msgs/msg/LaserScan | LD19 driver → RADO |
| `/cone_coordinates` | std_msgs/msg/Float32MultiArray | OpenVINO detector → RADO |
| `/sensor_data_live` | std_msgs/msg/Float32MultiArray | sensor publisher (TBD) → Flask dashboard |

Relative topic names resolve under the node's namespace. Most local endpoints specify depth 10; use `ros2 topic info <topic> -v` to verify actual QoS compatibility and measure frequency on the target system.

### Legacy message contracts

- Drive: joystick `axes[1]` → linear.x; `axes[3]` → angular.z. These direct axes are not verified physical velocities.
- Arm: the normal teleop routes joystick axes to Twist fields based on buttons. Verify meanings, signs and limits against firmware.
- ABEX stepper: -1/+1 are direction commands; +10/-10 are LED commands. Confirm neutral and timeout behavior at the receiver.
- Heading: `/imu_data` is interpreted as degrees, converted to radians. Confirm reference axis, sign and wrapping.
- Cone array: repeating `[index, center_x_px, center_y_px, class_id]`. Four zeros means no detection. Class IDs 1–7: yellow, blue, orange, large orange, red, green, others.
- Sensor array positions 0–10: MQ135 raw, temperature, humidity, pressure, soil moisture, soil temperature, soil conductivity, pH, nitrogen, phosphorus, potassium. Confirm units and validity with firmware; dashboard example gas calculations are not calibrated measurements.

## Launch profiles

All are in [my_launch/launch](../src/my_launch/launch/).

| File | Starts |
| --- | --- |
| `joy2.launch.py` | Two joystick nodes, remapped to /joy1 and /joy2 |
| `idmo_launch.launch.py` | Reset utilities, camera server, five micro-ROS agents |
| `abex_launch.launch.py` | Reset utilities, camera, dashboard, GPS, five agents |
| `rado_sensors.launch.py` | Reset utilities, LD19, GPS, five agents |
| `rado_recon.launch.py` | Recon camera stream |
| `rado_auto.launch.py` | Auto camera stream and cone detector |

Mission profiles do not start every controller. The ABEX dashboard still references the old workspace directory. Fixed startup delays, hardware paths and GPS-driven autonomous updates are tracked in the [backlog](BACKLOG.md).
