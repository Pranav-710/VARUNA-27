# Development guide

## Environment and build

Confirm the team's Ubuntu/ROS 2 distribution, processor, Python environment and micro-ROS agent version before deploying. The inherited manifests require review.

```bash
source /opt/ros/<distro>/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon list
colcon build --symlink-install
source install/setup.bash
colcon test
colcon test-result --verbose
```

Use the actual ROS distribution in place of `<distro>`.

| Dependency group | Required components |
| --- | --- |
| ROS core | rclcpp, rclpy, geometry_msgs, sensor_msgs, std_msgs |
| Navigation | geographic_msgs, geodesy |
| Launch | launch, launch_ros, ament_index_python |
| External drivers | joy, micro_ros_agent, nmea_navsat_driver, ldlidar_stl_ros2 |
| Python | OpenCV, NumPy, OpenVINO, Flask, pyserial |

Confirm and pin compatible external dependencies after a clean build. The bundled OpenVINO model uses both its XML and BIN files.

## Bench-test sequence

Physically disable or isolate motion before software tests. Use the team's verified stop mechanism and supervision for powered trials.

| Check | Pass criterion |
| --- | --- |
| Software | Source CI passes; intended packages build on the target Linux machine |
| ROS graph | Correct names, types, rates and QoS; one active motion command owner |
| Teleop | Correct axes, neutral, limits and disconnect behavior |
| Micro-ROS | Each board is uniquely identified; communication and reconnect confirmed |
| Sensors and vision | Correct units, frame mapping, freshness, cone classes and latency |
| Arm and autonomy | Limits, state transitions and safe stops tested offline before field trials |

Record the commit, hardware version and observed result for each test. A process starting is not a successful hardware test.

## Troubleshooting

| Problem | Check first |
| --- | --- |
| Missing executable | Sourced distro/workspace, `colcon list`, `ros2 pkg executables <package>` |
| Serial errors | Device register, stable aliases, permissions; legacy reset entry points are incomplete |
| No commands | Gamepad mapping, motion ownership, topic type/QoS and neutral behavior |
| No GPS/LiDAR | Driver installation, serial port, output topic and freshness |
| Camera/feed fails | Real camera path, competing capture processes, camera settings |
| Dashboard missing | Flask dependency and old workspace path; don't expose its debug server |
| Model missing | Keep XML/BIN together; use the launch model_path parameter |
| Unexpected motion | Stop motion, verify command ownership and sensor timestamps; replay offline |

## Daily commits

```bash
git switch main
git pull
git switch -c fix/short-description
# Make one focused change and test it.
git status
git diff
git add <changed-files>
git commit -m "Describe the change"
git push -u origin fix/short-description
```

Use feature/fix/docs branches and teammate review for motion- or power-related changes. Record test evidence and untested limitations. Do not commit secrets, build outputs or large recordings. The lightweight source check (`python scripts/check_workspace.py`) validates syntax and manifests; it is not a full ROS build.
