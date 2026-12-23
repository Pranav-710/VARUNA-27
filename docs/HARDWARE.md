# NUC hardware map

[Overview](../README.md) · [Setup](SETUP.md) · [Launch profiles](LAUNCH.md)

These names come from the current launch files and Python modules. The USB port identifies a connection on the NUC. The team still needs to record which physical board and firmware occupy each connection.

## Serial devices

| Linux path | Reset command | Agent process label | Physical board and firmware |
| --- | --- | --- | --- |
| `/dev/esp1` | `esp32rst` | `micro_ros_agent_0` | Unverified |
| `/dev/esp2` | `esp32rst1` | `micro_ros_agent_1` | Unverified |
| `/dev/esp3` | `esp32rst2` | `micro_ros_agent_2` | Unverified |
| `/dev/esp4` | `esp32rst3` | `micro_ros_agent_3` | Unverified |
| `/dev/esp5` | `esp32rst4` | `micro_ros_agent_4` | Unverified |

**The numbering starts in different places.** The first reset command has no suffix, the first agent label ends in 0 and the first device ends in 1. The [RADO sensors launch](../src/my_launch/launch/rado_sensors.launch.py) shows the complete pairing.

The [ABEX](../src/my_launch/launch/abex_launch.launch.py) and RADO sensors profiles request `nmea_navsat_driver/nmea_serial_driver` on **`/dev/gps` at 9600 baud** with `use_gnss` enabled. Check the receiver's output protocol and baud rate before expecting a fix. The ESP32 reset modules open their respective ports at 115200 baud.

Inspect the aliases without sending serial data.

```bash
for port in /dev/esp{1..5} /dev/gps
do
  if [ -c "$port" ]
  then
    printf '%s -> %s\n' "$port" "$(readlink -e "$port")"
  else
    printf '%s missing or unresolved\n' "$port"
  fi
done
ls -l /dev/serial/by-id/ /dev/serial/by-path/
```

Each active alias should resolve to a distinct device. If a by-ID entry is unavailable or duplicated, record the physical path and check the connection again after reconnecting. This repository assumes the aliases exist on the host. It does not install udev rules.

```bash
udevadm info --query=property --name=/dev/esp1 | grep -E '^(ID_PATH|ID_SERIAL)='
```

Repeat for each connected board. Verify that the GPS, LiDAR and serial agents do not compete for the same USB bridge. The [reset limitations](LAUNCH.md#before-a-hardware-launch) apply even when every alias resolves correctly.

## Camera ports

| USB port | ABEX, IDMO and Recon | Auto web stream | Cone detector |
| --- | --- | --- | --- |
| 2 | `lenovo` | `lenovo` | — |
| 3 | `logi_1080p` | Omitted | Launch default |
| 6 | `asus_black` | `black` | — |
| 7.2 | `logi_720p` | `logiblack` | — |

The [four-camera configuration](../src/py_pubsub/py_pubsub/camfeed_abex.py) and [Auto configuration](../src/py_pubsub/py_pubsub/camfeed_auto.py) use fixed V4L2 paths. Port 3 is reserved for the [detector launch](../src/openvino_cone_detection/launch/openvino_cone_detection.launch.py) during Auto. The name `logi_1080p` identifies the camera. The web streams request 640 × 480 frames.

```bash
for port in 2 3 6 7.2
do
  ls -l "/dev/v4l/by-path/pci-0000:00:14.0-usb-0:${port}:1.0-video-index0"
done
```

If the hub layout changes, compare with `ls -l /dev/v4l/by-path/`. The detector accepts a `camera_device` launch argument. The four camera servers keep their own path dictionaries.

## LD19 LiDAR

The RADO sensors profile starts the external `ldlidar_stl_ros2/ld19.launch.py`. Its serial settings and published scan name come from the installed driver. The [controller](../src/cpp_pubsub/src/rado_final.cpp) subscribes to `/ldlidar_node/scan`.

```bash
ros2 topic list -t | grep LaserScan
```

Inspect the topic that actually appears. If the driver publishes `/scan`, the current controller needs a matching remap or configuration change. Check scan orientation and angular coverage before using the distances. The controller assumes a cropped scan and divides the ranges by index.

## Record a verified connection

For each board, record the board label, firmware revision, subsystem, USB path and test result. Use the wiring table for connector details once the harness has been checked. Keep credentials and private network details out of this public repository.

| Cable ID | From and to | Connector and pins | Signals and ratings | Checked by and date |
| --- | --- | --- | --- | --- |
| Pending | — | — | — | — |
