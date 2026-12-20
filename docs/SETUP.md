# Development setup

## 1. Confirm the environment

The baseline consists of ROS 2 C++ and Python packages and assumes Linux device paths. Record the actual ROS 2 distribution, Ubuntu version, processor, Python environment and micro-ROS agent version after the team agrees on them. Do not mix different ROS distributions in the same sourced workspace.

## 2. Build the workspace

From the root, in a terminal with colcon and rosdep available:

```bash
source /opt/ros/<confirmed-distro>/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon list
colcon build --symlink-install
source install/setup.bash
colcon test
colcon test-result --verbose
```

The expected local package names are `cpp_pubsub`, `py_pubsub`, `my_launch` and `openvino_cone_detection`. The placeholder and dependency gaps mean the commands are a procedure, not a verified clean install.

## 3. Dependency checklist

| Source imports or launch references | Purpose | Status |
| --- | --- | --- |
| rclcpp, rclpy, geometry_msgs, sensor_msgs, std_msgs | ROS nodes and messages | Required |
| geographic_msgs, geodesy | GPS goal conversion in RADO | Required |
| launch, launch_ros, ament_index_python | Launch and package discovery | Required |
| joy | Gamepad input | Referenced externally |
| micro_ros_agent | Five serial micro-ROS agent instances | Not bundled |
| nmea_navsat_driver | GPS driver | Not bundled |
| ldlidar_stl_ros2 | LD19 scan driver | Not bundled |
| OpenCV, NumPy, OpenVINO | Camera processing and inference | Versions to verify |
| Flask, pyserial | Dashboard, streaming, reset scripts | Versions to verify |

Do not blindly install a dependency based on a legacy manifest. Reconcile manifests with actual imports and pin compatible non-ROS Python dependencies after a successful Linux build. The dependency versions and microcontroller firmware are not present in this baseline.

## 4. Bringup preparation

Check devices with `ls -l /dev/serial/by-id/` and `ls -l /dev/v4l/by-id/`. Legacy names `/dev/esp32_1` through `/dev/esp32_5` and `/dev/gps` may require persistent device aliases. The launch files also assume camera paths tied to an older machine.

Do not run mission launch files until the team's wiring register is complete, device paths have been checked and motion outputs are physically disabled.
