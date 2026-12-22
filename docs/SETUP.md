# Build on Ubuntu 24.04 and ROS 2 Jazzy

Use a new terminal and a clean checkout. Old Humble build directories contain absolute paths and Python 3.10 artifacts. Keep them out of the Jazzy workspace.

## 1. Prepare the environment

Start with ROS 2 Jazzy already installed. Install the build tools and initialize rosdep if needed.

```bash
source /opt/ros/jazzy/setup.bash
sudo apt update
sudo apt install python3-colcon-common-extensions python3-rosdep
if [ ! -f /etc/ros/rosdep/sources.list.d/20-default.list ]; then
  sudo rosdep init
fi
rosdep update
```

From the repository root, resolve dependencies for all four packages.

```bash
rosdep install --from-paths src --ignore-src --rosdistro jazzy -y \
  --skip-keys "micro_ros_agent ldlidar_stl_ros2"
ros2 pkg prefix geodesy
ros2 pkg prefix geographic_msgs
python3 -c "import cv2, flask, numpy, serial"
```

The two skipped keys are external source workspaces. If geodesy is missing, install `ros-jazzy-geodesy` and `ros-jazzy-geographic-msgs` with apt. A source build of geodesy 1.0.6 also works as a sourced underlay. The Flask and serial modules use the Ubuntu packages `python3-flask` and `python3-serial`.

## 2. Build the repository

```bash
colcon list --base-paths src
colcon build --symlink-install --base-paths src
source install/local_setup.bash
python3 scripts/check_workspace.py
ros2 pkg executables cpp_pubsub
ros2 pkg executables py_pubsub
```

Expect four packages, seven C++ executables and fourteen py_pubsub commands. If memory is limited, use `MAKEFLAGS=-j2 colcon build --executor sequential --symlink-install`.

## 3. Check the installation without operating hardware

```bash
colcon test --base-paths src
colcon test-result --verbose
ros2 launch my_launch nuc_idmo.launch.py --show-args
for i in esp32rst esp32rst1 esp32rst2 esp32rst3 esp32rst4; do
  ros2 run py_pubsub "$i" --dry-run
done
```

The source check also runs on GitHub. It checks manifests, package names, Python syntax, camera and reset entry points, and stale scan references. Run the colcon tests for ROS-dependent code. The XML linter uses the ROS package schema and needs access to it or a local XML catalog.

## 4. Add the external drivers

The NUC uses separate Jazzy builds of the micro-ROS agent and the LD19 driver. In each terminal that launches hardware, source the installed workspaces before this repository. Adjust the paths to match the machine.

```bash
source /opt/ros/jazzy/setup.bash
source ~/microros_ws/install/local_setup.bash
source ~/ldlidar_ros2_ws/install/local_setup.bash
source install/local_setup.bash
ros2 pkg executables micro_ros_agent
ros2 pkg prefix ldlidar_stl_ros2
ros2 pkg executables nmea_navsat_driver
ros2 pkg executables joy
```

The NMEA driver uses `/dev/gps` at 9600 baud by default. With an existing u-blox node, select `gps:=false` and verify its NavSatFix reaches `/fix`. Avoid opening the same device from both drivers. The LD19 launch file selects its own serial device. Check it against the [hardware register](HARDWARE.md).

## 5. Optional cone perception

The model XML and BIN are installed together. The Python OpenVINO runtime is separate. Verify that the interpreter used by the installed entry point can import it before launching perception.

```bash
python3 -c "from openvino import Core; print(Core().available_devices)"
ros2 launch openvino_cone_detection openvino_cone_detection.launch.py --show-args
```

If using a virtual environment, build with the same interpreter and access to ROS system packages. Check the selected camera, model path and compute device on the NUC before field use.

## Contributing

Work on a focused branch and include the test result and hardware revision in your pull request. Ask a teammate to review motion or power changes. Keep launch profiles, dependencies and the [interface register](ARCHITECTURE.md) in sync. Exclude generated files, secrets, recordings and local settings.
