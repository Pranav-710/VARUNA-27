# NUC launch guide

Use the [Jazzy build guide](SETUP.md) first. The NUC archive and the existing repository contained packages with the same names. Their tools now share a single workspace. The original five-board mission names are preserved.

## Choose one hardware profile

Inspect the arguments without starting processes.

```bash
ros2 launch my_launch orion_drive.launch.py --show-args
ros2 launch my_launch rado_launch.launch.py --show-args
```

| Launch file in [my_launch](../src/my_launch/launch/) | ESP32s | Other processes |
| --- | ---: | --- |
| `orion_drive.launch.py` | 1 | Compact camera stream, optional single-gamepad `ps4` |
| `nuc_idmo.launch.py` | 2 | Compact camera stream, optional `nuc_2ps4` with the NUC arm layout |
| `rado_launch.launch.py` | 3 | Compact camera stream, LD19 and GPS |
| `idmo_launch.launch.py` | 5 | Existing IDMO camera stream |
| `abex_launch.launch.py` | 5 | ABEX cameras, GPS and science dashboard |
| `rado_sensors.launch.py` | 5 | LD19 and GPS |

Each row starts one serial agent per board. Default aliases start at `/dev/esp32_1`. For a single-board bench test with actuators isolated and the device identity confirmed, the following starts only the serial agent.

```bash
ros2 launch my_launch orion_drive.launch.py \
  port_1:=/dev/esp32_1 reset:=false camera:=false teleop:=false
```

- Override `port_1` through `port_N` as needed. Use one unique physical device per agent and close serial monitors first.
- With `reset:=true` (default), the reset utility pulses RTS with DTR deasserted and closes the device. Each agent waits for its reset to succeed. A failed reset skips that board’s agent. Confirm the bridge wiring before enabling reset.
- `camera:=false`, `gps:=false` and `lidar:=false` omit those processes on profiles that include them. GPS also accepts `gps_port` and `gps_baud`.
- `teleop:=true` enables the named controller only on the one- and two-board profiles. The default is off. Provide joystick messages separately. All other hardware profiles leave command ownership to the operator.
- `esp32rst`, `esp32rst1`, `esp32rst2`, `esp32rst3` and `esp32rst4` map to boards 1–5. Each accepts `--port`, `--baud` and `--dry-run`.

## Sensor diagnostics

With the drivers running, inspect inputs before enabling a controller.

```bash
ros2 topic info /scan -v
ros2 topic hz /scan
ros2 topic echo /fix --once
ros2 topic echo /imu_data --once
ros2 run cpp_pubsub lidarmin
```

Stop continuous commands with Ctrl+C. `lidarmin` reports the nearest valid return over the full scan. On an older system, remap the subscription with `--ros-args -r /scan:=/ldlidar_node/scan`. The active Jazzy driver uses `/scan`.

`ros2 run cpp_pubsub gps_sub` publishes a diagnostic `/gps_data` sample for each valid fix after the first heading arrives. Check the heading timestamp separately. This display helper can reuse an old heading.

## Operator and camera profiles

| Launch file | Use |
| --- | --- |
| `joy2.launch.py` | Publish two gamepads on `/joy1` and `/joy2`. The single-gamepad node expects `/joy`. |
| `cam_active.launch.py` | Publish compressed images from indices 0, 2 and 4. Add `viewer:=true` only with a local display. |
| `rado_recon.launch.py` | Stream the four mission camera paths and GPS data. |
| `rado_auto.launch.py` | Stream three cameras and reserve the Logitech path for cone inference. This does not start RADO driving. |

The compact `camfinal` server reads indices 0 and 2. The mission camera server accepts device-path overrides via `VARUNA_CAMERA_LENOVO`, `VARUNA_CAMERA_LOGITECH`, `VARUNA_CAMERA_BLACK` and `VARUNA_CAMERA_LOGIBLACK`. Configure the detector’s camera separately. Use one web stream at a time on port 5000. The ABEX dashboard runs on port 5002. Both bind to all interfaces and need a trusted network. The dashboard labels the gas estimates as uncalibrated.

For a local green-marker check, run `ros2 run py_pubsub color_detect --camera 0` with that camera free and a desktop display available. Press Q to close the window.
