# Launch profiles

[Overview](../README.md) · [Setup](SETUP.md) · [Port map](HARDWARE.md) · [ROS topics](ARCHITECTURE.md) · [Mission guide](MISSIONS.md)

The [launch package](../src/my_launch/setup.py) installs six profiles. Each starts a different set of processes. None starts the C++ drive or arm controllers.

For the complete terminal-by-terminal sequences for IDMO, ABEx and both RADO stages, start with [Launching the tasks](../README.md#launching-the-tasks). The [mission guide](MISSIONS.md) explains what each profile supports, field readiness checks and the transition between manual and autonomous delivery.

## Choose a profile

| Profile and source | Processes requested | What to check |
| --- | --- | --- |
| [`joy2.launch.py`](../src/my_launch/launch/joy2.launch.py) | Two `joy_node` instances for device IDs 0 and 1 | Each controller updates its own topic |
| [`idmo_launch.launch.py`](../src/my_launch/launch/idmo_launch.launch.py) | Five resets, IDMO video and five agents | Four camera paths and five serial bridges |
| [`abex_launch.launch.py`](../src/my_launch/launch/abex_launch.launch.py) | Five resets, ABEX video, science dashboard, NMEA GPS and five agents | Dashboard path, GPS alias and heading source |
| [`rado_sensors.launch.py`](../src/my_launch/launch/rado_sensors.launch.py) | Five resets, LD19, NMEA GPS and five agents | Scan topic and orientation, GPS fix and board identities |
| [`rado_recon.launch.py`](../src/my_launch/launch/rado_recon.launch.py) | Recon camera server with GPS display | Provide `/fix` separately |
| [`rado_auto.launch.py`](../src/my_launch/launch/rado_auto.launch.py) | Auto camera server followed by the OpenVINO detector | USB port 3 belongs to the detector. Provide `/fix` separately. |

## What the mission launch actually starts

The three board bring-up profiles share the same five serial aliases, but have different sensor and camera requirements. This inventory is based on the launch descriptions and the camera server modules. A requested process can still fail to start.

| Component | IDMO | ABEx | RADO Recon | RADO Auto |
| :--- | :--- | :--- | :--- | :--- |
| Joy devices 0 and 1 | Separate Joy launch | Separate Joy launch | Separate Joy launch | Stopped during autonomy |
| Five ESP resets and agents | IDMO launch | ABEx launch | RADO sensor launch | Retain RADO sensor launch |
| NMEA GPS | — | ABEx launch | RADO sensor launch | Retain RADO sensor launch |
| LD19 | — | — | RADO sensor launch | Retain RADO sensor launch |
| Camera server | `camfeed_idmo` | `camfeed_abex` | `camfeed_recon` | `camfeed_auto` |
| Camera USB paths | 2, 3, 6, 7.2 | 2, 3, 6, 7.2 | 2, 3, 6, 7.2 | 2, 6, 7.2 |
| Cone detector | — | — | — | USB port 3 via OpenVINO launch |
| Science dashboard | — | Requested by ABEx launch | — | — |
| Motion controller | `2ps4` | `ps4_abex` | `2ps4` | `rado_final` |

The dash means the selected profile makes no request to start that component. The [port map](HARDWARE.md) identifies USB paths and alias names. The heading source and science publishers require their hardware-side implementation.

### Configured process schedule

These are the **TimerAction delays in the checked-in launch files**, in seconds from starting the respective launch description. They are not measured boot times, success acknowledgements or experimental performance data. Reset completion, serial agent connectivity, camera readiness and valid sensor samples are separate conditions.

| Requested process | IDMO | ABEx | RADO sensors |
| :--- | ---: | ---: | ---: |
| reset `/dev/esp1` | 0 | 0 | 0 |
| reset `/dev/esp2` | 1 | 0.5 | 0.5 |
| reset `/dev/esp3` | 1.5 | 1 | 0.75 |
| reset `/dev/esp4` | 1.75 | 1.5 | 1 |
| reset `/dev/esp5` | 2 | 2 | 1.25 |
| Camera server | 0.5 | 2.75 | — |
| Science dashboard | — | 2.5 | — |
| LD19 | — | — | 1.5 |
| GPS | — | 3.5 | 1.75 |
| Agent `/dev/esp1` | 2.25 | 3 | 2 |
| Agent `/dev/esp2` | 2.5 | 4 | 2.25 |
| Agent `/dev/esp3` | 2.75 | 4.25 | 2.5 |
| Agent `/dev/esp4` | 3 | 4.5 | 2.75 |
| Agent `/dev/esp5` | 3.25 | 4.75 | 3 |

The Recon wrapper starts its camera server immediately. The Auto wrapper requests its camera server immediately and includes the detector after a configured one-second delay. That delay is not a camera-release or model-readiness check.

### Base-station views

The current servers bind to all interfaces on the NUC. Access them only over the approved isolated team link. Use the NUC address in the browser instead of the loopback address when off the NUC.

| Service | NUC address | Available interface |
| :--- | :--- | :--- |
| Active IDMO / ABEx / Recon / Auto camera server | `http://127.0.0.1:5000/` | Live page and `/video/<camera_name>` |
| ABEx camera telemetry | Port 5000 | `/gps_data`, `/imu_data`, overlay toggle via `POST /toggle_overlay` |
| Recon / Auto camera telemetry | Port 5000 | `/gps_data` |
| ABEx science dashboard | `http://127.0.0.1:5002/` | `/api/raw`, `/api/data`, `/api/status` and sensor-specific JSON endpoints |

The IDMO profile does not expose the GPS sidebar or science API. Auto does not show the camera reserved by the detector. The science dashboard reports the latest values; it is not a recording service. Never start two camera servers on port 5000 at once.

## Before a hardware launch

> [!WARNING]
> Keep actuators isolated for bench checks. Confirm the stop mechanism and board identities before powered trials. A running micro-ROS agent alone does not establish that a board is ready.

- **Reset scripts can toggle hardware and then fail.** The [registered commands](../src/py_pubsub/setup.py) expect `main()`, but the five modules open serial ports during import. Avoid importing them as a diagnostic. Launch timers proceed independently of reset success.
- **ABEX uses a legacy dashboard path.** It invokes `orion_ws/src/py_pubsub/py_pubsub/app.py`. A VARUNA-only checkout will not normally have that path. See the [dashboard workaround](MISSIONS.md#abex-dashboard-workaround). The [dashboard code](../src/py_pubsub/py_pubsub/app.py) enables Flask debug mode on all interfaces at port 5002. Keep it isolated.
- **Choose one camera server.** All four bind to port 5000 on all interfaces and open cameras during module import. Use a trusted, isolated network. Stop the previous server before switching views.
- **Choose one controller.** `2ps4`, `ps4_abex` and `rado_final` share the drive and arm topics. Check for existing publishers before starting any controller.

To inspect a description without starting its processes, use `--show-args` in a [sourced terminal](SETUP.md#build-and-verify).

```bash
ros2 launch my_launch rado_sensors.launch.py --show-args
ros2 launch openvino_cone_detection openvino_cone_detection.launch.py --show-args
```

The six `my_launch` profiles use fixed settings. The detector has its own launch arguments. The RADO wrapper does not forward them.

## Gamepads

With motion controllers stopped, run the input nodes in one terminal.

```bash
ros2 launch my_launch joy2.launch.py
```

In another sourced terminal, move one gamepad at a time. Each echo exits after one message.

```bash
ros2 topic echo /joy1 --once
ros2 topic echo /joy2 --once
```

Check that the drive pad changes `/joy1` and the arm pad changes `/joy2`. The controllers read axes 1 and 3 and arm buttons 0 through 3. Confirm the array lengths and neutral values before starting teleoperation.

## Cameras and cone detection

For the four-camera view without board resets, use Recon. Open `http://127.0.0.1:5000/` on the NUC. The GPS display needs a separate fix publisher.

```bash
ros2 launch my_launch rado_recon.launch.py
```

Stop Recon with Ctrl+C before testing the detector. To inspect cones without the camera web server, run the detector directly.

```bash
ros2 launch openvino_cone_detection openvino_cone_detection.launch.py \
  device:=CPU target_color:=all show_visualization:=false
```

Then inspect the [detection array](ARCHITECTURE.md#cone-detections) from a second terminal.

```bash
ros2 topic echo /cone_coordinates --once
```

A message of four zeros means no accepted detection in that frame. If nothing arrives, check camera ownership, the installed model pair and the detector log. For video and detection together, stop the standalone detector and use `ros2 launch my_launch rado_auto.launch.py`.

## Check an active ROS graph

These commands inspect the graph without publishing motion commands.

```bash
ros2 node list
ros2 topic list -t
ros2 topic info /cmd_vel1 --verbose
ros2 topic info /cmd_vel2 --verbose
ros2 topic info /fix --verbose
ros2 topic info /ldlidar_node/scan --verbose
```

A topic can be absent until a matching node starts. If you see `/scan` instead of `/ldlidar_node/scan`, check the [LD19 integration notes](HARDWARE.md#ld19-lidar). Compare endpoint types and QoS as well as names. Resolve unexpected publishers before any powered operation. Retain any unreviewed diagnostic results on a separate review branch, not on `main`.
