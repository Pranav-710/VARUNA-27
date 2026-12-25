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

A topic can be absent until a matching node starts. If you see `/scan` instead of `/ldlidar_node/scan`, check the [LD19 integration notes](HARDWARE.md#ld19-lidar). Compare endpoint types and QoS as well as names. Record unexpected publishers before any powered test.
