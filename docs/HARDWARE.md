# Hardware & wiring register

The following entries are references extracted from the legacy software. The actual 2027 hardware, pinouts, electrical ratings and owner assignments require team verification.

## Inventory

| Subsystem | Legacy software reference | Current hardware / owner |
| --- | --- | --- |
| Compute | Intel NUC, Ubuntu 24.04, ROS 2 Jazzy | Confirm NUC model and owner |
| Microcontrollers | ESP32 aliases 1 through 5 | TBD |
| Drive | /cmd_vel1 | TBD |
| Arm | /cmd_vel2, /stepper_cmd | TBD |
| GPS | /dev/gps, NMEA driver | TBD |
| LiDAR | LD19, ldlidar_stl_ros2, /scan | Confirm port and mount |
| IMU | Integer heading | TBD |
| Cameras | Mission-specific camera aliases | TBD |
| Science | BME280, MQ135, NPK dashboard fields | TBD |
| Power, PCB, IoT | Not included in supplied workspace | TBD |

Confirm part numbers, revisions, datasheets, interfaces and power requirements before completing this register.

## Device aliases

[Hardware profiles](NUC.md) support one, two, three or five serial agents. The per-board port is shared by the reset script and the matching agent. Confirm physical identities even when the alias strings differ. The installed LD19 launch file may use /dev/ttyUSB0. Avoid assigning that same USB bridge to an ESP32 or the GPS.

| Legacy alias | Physical device and persistent identifier |
| --- | --- |
| /dev/esp32_1 | TBD |
| /dev/esp32_2 | TBD |
| /dev/esp32_3 | TBD |
| /dev/esp32_4 | TBD |
| /dev/esp32_5 | TBD |
| /dev/gps | TBD |
| Cameras / LiDAR | TBD |

Use `ls -l /dev/serial/by-id/` and `ls -l /dev/v4l/by-id/` on the target machine to identify actual devices. Do not guess which board belongs to a motion subsystem.

## Wiring records

| Cable ID | From → to | Connector / pin / signal | Rating | Verification |
| --- | --- | --- | --- | --- |
| TBD | TBD | TBD | TBD | Pending |

Record polarity, grounds, connector orientation, power-off continuity, protection specifications, labeling and strain relief. Review against datasheets and the actual harness before energizing; last year's wiring is not evidence that this year's connections are correct.
