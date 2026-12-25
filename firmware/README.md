# VARUNA-27 firmware inventory

Historical ESP32 sketches retained for subsystem review. The source is the public [Arduino collection](https://github.com/Pranav-710/Arduino/tree/fca3f7d58caa342eb8d55e6c00b6d8d05a4f8a78) at commit `fca3f7d58caa`. All copied .ino files are byte-for-byte originals.

> [!IMPORTANT]
> This is a reference collection for the rover integration. No sketch in this branch has been designated the final VARUNA-27 board firmware. Hardware completion, pin mapping and compatibility with the current ROS 2 Jazzy workspace need confirmation.

## Source inventory (F01–F05)

Each sketch has its own folder with a matching filename so it can be opened individually in Arduino IDE. The drive and arm groups contain alternative revisions. Match the ROS message type, wiring, expected motor behavior and software versions before selecting a version.

| Item | Subsystem | Sketch | ROS interface | Review status | Original |
| --- | --- | --- | --- | --- | --- |
| F01 | drive | [6wheel.ino](historical/drive/6wheel/6wheel.ino) | Subscribe `/cmd_vel1` (Twist) | Candidate drive revision | [Source](https://github.com/Pranav-710/Arduino/blob/fca3f7d58caa342eb8d55e6c00b6d8d05a4f8a78/arduino%20codes/6wheel.ino) |
| F01 | drive | [stepdepp.ino](historical/drive/stepdepp/stepdepp.ino) | Subscribe `/cmd_vel1` (Twist) | Candidate drive revision | [Source](https://github.com/Pranav-710/Arduino/blob/fca3f7d58caa342eb8d55e6c00b6d8d05a4f8a78/arduino%20codes/stepdepp.ino) |
| F01 | drive | [stepper_drive.ino](historical/drive/stepper_drive/stepper_drive.ino) | Subscribe `/cmd_vel1` (Twist) | Candidate drive revision | [Source](https://github.com/Pranav-710/Arduino/blob/fca3f7d58caa342eb8d55e6c00b6d8d05a4f8a78/arduino%20codes/stepper_drive.ino) |
| F01 | drive | [teleop.ino](historical/drive/teleop/teleop.ino) | Subscribe `/cmd_vel1` (Twist) | Candidate drive revision | [Source](https://github.com/Pranav-710/Arduino/blob/fca3f7d58caa342eb8d55e6c00b6d8d05a4f8a78/arduino%20codes/teleop.ino) |
| F02 | arm | [bevel_arm.ino](historical/arm/bevel_arm/bevel_arm.ino) | Subscribe `/cmd_vel2` (Twist) | Candidate arm revision | [Source](https://github.com/Pranav-710/Arduino/blob/fca3f7d58caa342eb8d55e6c00b6d8d05a4f8a78/arduino%20codes/bevel_arm.ino) |
| F02 | arm | [hogger.ino](historical/arm/hogger/hogger.ino) | Subscribe `/cmd_vel2` (Twist) | Candidate arm revision | [Source](https://github.com/Pranav-710/Arduino/blob/fca3f7d58caa342eb8d55e6c00b6d8d05a4f8a78/arduino%20codes/hogger.ino) |
| F03 | heading | [bno085microros.ino](historical/heading/bno085microros/bno085microros.ino) | Publish `/imu_data` (Float32) | Type differs from current NUC heading input | [Source](https://github.com/Pranav-710/Arduino/blob/fca3f7d58caa342eb8d55e6c00b6d8d05a4f8a78/arduino%20codes/bno085microros.ino) |
| F03 | heading | [bnocompass.ino](historical/heading/bnocompass/bnocompass.ino) | Publish `/imu_data` (Int32) | Type matches current NUC input; verify heading convention | [Source](https://github.com/Pranav-710/Arduino/blob/fca3f7d58caa342eb8d55e6c00b6d8d05a4f8a78/arduino%20codes/bnocompass.ino) |
| F03 | heading | [bnomicroros.ino](historical/heading/bnomicroros/bnomicroros.ino) | Publish `/imu_data` (Int32) | Type matches current NUC input; verify heading convention | [Source](https://github.com/Pranav-710/Arduino/blob/fca3f7d58caa342eb8d55e6c00b6d8d05a4f8a78/arduino%20codes/bnomicroros.ino) |
| F04 | science | [compass.ino](historical/science/compass/compass.ino) | Publish `sensor_data_live` (Float32MultiArray), subscribe `stepper_cmd` (Int8) | Candidate science-board revision | [Source](https://github.com/Pranav-710/Arduino/blob/fca3f7d58caa342eb8d55e6c00b6d8d05a4f8a78/arduino%20codes/compass.ino) |
| F05 | stepper | [step.ino](historical/stepper/step/step.ino) | Subscribe `stepper_angle` (Float32) | Incompatible with ABEX Int8 stepper command | [Source](https://github.com/Pranav-710/Arduino/blob/fca3f7d58caa342eb8d55e6c00b6d8d05a4f8a78/arduino%20codes/step.ino) |

The `compass.ino` filename is historical. Its actual code publishes an 11-element science telemetry array and listens for an Int8 stepper command. Compare its data layout with the [NUC science dashboard interface](../docs/ARCHITECTURE.md#science-telemetry).

## Device assignment

The [NUC port map](../docs/HARDWARE.md#serial-devices) identifies five serial aliases. None of the historical sketches establishes which physical board is connected to a particular alias for the 2027 rover.

| Alias | Physical board | Firmware revision | Verification |
| --- | --- | --- | --- |
| `/dev/esp1` | To confirm | To confirm | Pending |
| `/dev/esp2` | To confirm | To confirm | Pending |
| `/dev/esp3` | To confirm | To confirm | Pending |
| `/dev/esp4` | To confirm | To confirm | Pending |
| `/dev/esp5` | To confirm | To confirm | Pending |

No additional completed firmware for an unidentified board is assumed. The standalone `step.ino` is included only as a historical reference. It expects a different stepper command type from ABEX.

## Related differential-drive firmware (F06)

The independent [differential-drive-controller](https://github.com/Pranav-710/differential-drive-controller) and [ros2-slam-bot](https://github.com/Pranav-710/ros2-slam-bot) projects use separate two-wheel robot hardware and configurations. They retain the earlier firmware and calibration sketches at their original paths. Keep those references in their respective repositories.

| Earlier reference | Location |
| --- | --- |
| Encoder RPM reader | [01_encoder_read.ino](https://github.com/Pranav-710/differential-drive-controller/blob/32b6e98abb661655aa74be45c4501667c768d450/experiments/01_encoder_read/01_encoder_read.ino) |
| PWM direction test | [02_pwm_direction.ino](https://github.com/Pranav-710/differential-drive-controller/blob/32b6e98abb661655aa74be45c4501667c768d450/experiments/02_pwm_direction/02_pwm_direction.ino) |
| Single-wheel fixed-gain PI test | [03_serial_pi.ino](https://github.com/Pranav-710/differential-drive-controller/blob/32b6e98abb661655aa74be45c4501667c768d450/experiments/03_serial_pi/03_serial_pi.ino) |
| Original integrated drive | [drive_controller.ino](https://github.com/Pranav-710/differential-drive-controller/blob/32b6e98abb661655aa74be45c4501667c768d450/firmware/drive_controller/drive_controller.ino) and [control_math.h](https://github.com/Pranav-710/differential-drive-controller/blob/32b6e98abb661655aa74be45c4501667c768d450/firmware/drive_controller/control_math.h) |
| Original SLAM tick publisher | [drive_controller.ino](https://github.com/Pranav-710/ros2-slam-bot/blob/0bfdedd24272b8db866585af4022ec5f4d8377a5/firmware/drive_controller/drive_controller.ino) |

The two-wheel projects' new automatic PID calculator, differential-drive controller and onboard SLAM odometry sketch have separate firmware folders in the respective repositories. They are not assigned to any VARUNA-27 board by this inventory.

## Before integration

- Record the physical mechanism, ESP32 board, source commit, serial alias, Arduino core and micro-ROS library for each selected sketch.
- Check publisher and subscriber message types against the [ROS interface documentation](../docs/ARCHITECTURE.md#topic-reference).
- Verify wiring, pin assignments, stop behavior and the independent motor power cutoff. Keep actuators isolated during initial checks.
- Record compilation, serial communication and bench observations before reporting any historical candidate as complete.

The NUC ROS source, launch profiles, existing hardware map and archive are preserved.
