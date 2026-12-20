# ROS 2 interface register

Interfaces are extracted from the inherited source. Publisher/subscriber endpoints in missing firmware or other workspaces have not been verified. Topics with relative names resolve under the node's namespace.

| Topic (root namespace) | Type | Observed publisher | Observed subscriber |
| --- | --- | --- | --- |
| /joy1 | sensor_msgs/msg/Joy | joy_node1 | 2ps4 or ps4_abex |
| /joy2 | sensor_msgs/msg/Joy | joy_node2 | 2ps4 or ps4_abex |
| /cmd_vel1 | geometry_msgs/msg/Twist | Teleop or rado_final | TBD |
| /cmd_vel2 | geometry_msgs/msg/Twist | Teleop or rado_final | TBD |
| /stepper_cmd | std_msgs/msg/Int8 | ps4_abex | TBD |
| /fix | sensor_msgs/msg/NavSatFix | GPS driver (launch reference) | rado_final and GPS dashboards |
| /imu_data | std_msgs/msg/Int32 | TBD | rado_final and ABEX dashboard |
| /ldlidar_node/scan | sensor_msgs/msg/LaserScan | LD19 driver (launch reference) | rado_final |
| /cone_coordinates | std_msgs/msg/Float32MultiArray | openvino_cone_detection_node | rado_final |
| /sensor_data_live | std_msgs/msg/Float32MultiArray | TBD | flask_sensor_subscriber |

Most local ROS endpoints pass queue depth 10; record actual offered/requested reliability, durability and rates using `ros2 topic info <topic> -v`. A depth argument alone does not verify compatibility with an external driver.

## Legacy message contracts

- Drive joystick: `axes[1]` maps to Twist linear.x; `axes[3]` maps to angular.z. Values are direct joystick axes, not verified physical m/s and rad/s.
- The normal arm teleop uses buttons to route one joystick axis to different Twist fields. Confirm each field's meaning, sign and limit against firmware.
- ABEX stepper topic sends -1 and +1 for direction, +10 and -10 for LED controls. No explicit neutral message is published on button release; confirm firmware timeout/stop handling.
- IMU input is treated by the controller as heading in degrees, converted to radians. Confirm the reference axis, sign and wrap convention.
- Cone detections use repeating four-value records: `[index, center_x_px, center_y_px, class_id]`. All zeros means no detection. Class IDs 1–7 correspond to yellow, blue, orange, large orange, red, green and others.
- Sensor array uses positions 0–10 in order: MQ135 raw, temperature, humidity, pressure, soil moisture, soil temperature, soil conductivity, pH, nitrogen, phosphorus and potassium. Verify units and validity with the sensor firmware. Example gas conversion factors in the dashboard are not calibrated concentration measurements.
