# Troubleshooting

| Symptom | Start here |
| --- | --- |
| Package or executable not found | Source the correct ROS environment and workspace; check `colcon list` and `ros2 pkg executables <package>`. |
| Serial alias does not exist | Compare `/dev/serial/by-id/` with the wiring register; verify the actual board and permission rather than guessing. |
| Reset executable errors | The current reset scripts run serial operations at import but have no main function even though setup.py registers one. See backlog. |
| No joystick commands | Check device IDs, joystick mapping, topic names, subscriber QoS and axis values; bench-test without actuators. |
| No GPS or LiDAR updates | Confirm external driver is installed, correct serial device is used, and output topic/type/QoS matches the interface register. |
| Camera fails | Verify camera path, ownership by only the intended process, actual resolution and capture support. |
| Dashboard missing | Verify Flask/pyserial dependencies and old orion_ws path. Never expose the debug server to untrusted networks. |
| Cone model not found | Confirm both inherited XML and BIN files exist together; use launch model_path rather than relying on the direct node's old relative default. |
| Autonomy behaves unexpectedly | Stop motion, inspect command ownership and sensor timestamps; replay offline before enabling actuators again. |
