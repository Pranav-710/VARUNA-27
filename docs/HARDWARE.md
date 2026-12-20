# Hardware inventory — to verify

Names below are **software references**, not confirmed components installed on the 2027 rover. Fill in the actual part numbers, revisions, power requirements and responsible owners once the team confirms the final assembly.

| Subsystem | Reference in inherited software | Actual hardware / owner / status |
| --- | --- | --- |
| Main compute | Linux ROS 2 host | TBD |
| Microcontrollers | Five serial aliases named esp32_1 through esp32_5 | TBD |
| Drive | cmd_vel1 consumer | TBD |
| Arm | cmd_vel2 and stepper_cmd consumers | TBD |
| GPS | /dev/gps, nmea_navsat_driver | TBD |
| LiDAR | LD19 launch reference | TBD |
| IMU | Integer heading input | TBD |
| Cameras | Lenovo, Logitech and other camera aliases | TBD |
| Environmental sensors | BME280, MQ135 and NPK-related dashboard fields | TBD |
| Power and protection | Not documented in supplied source | TBD |
| PCB and IoT | Not supplied in this workspace | TBD |

For each component, attach the datasheet or manufacturer link, power rating, interface, connector and test record. Confirm whether the legacy model and sensor assumptions still apply.
