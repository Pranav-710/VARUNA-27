# Set up the NUC workspace

[Overview](../README.md) · [Hardware](HARDWARE.md) · [Launch profiles](LAUNCH.md)

The target is Ubuntu 24.04 with ROS 2 Jazzy. Run the commands in Bash. Start with the source check, then build the workspace before adding hardware drivers.

## Choose your checkout

### Fresh checkout

Use a new directory so an existing NOIR-26 workspace stays intact.

```bash
git clone https://github.com/Pranav-710/VARUNA-27.git ~/varuna27_ws
cd ~/varuna27_ws
python3 scripts/check_workspace.py
```

### Existing NUC checkout

From the existing workspace root, inspect the current branch, uncommitted work and remote destinations.

```bash
git status -sb
git remote -v
git branch -vv
```

On the original NUC checkout, `origin` points to `jivalz/NOIR-26` and `varuna` points to `Pranav-710/VARUNA-27`. A local branch named `main` can still track NOIR-26. If that is your setup, use the fresh checkout above to build the published version. Keep your edited checkout until you have compared any unpublished work.

For a clean VARUNA clone, confirm the fetch and push destinations both point to this project before updating.

```bash
git remote get-url origin
git remote get-url --push origin
git status -sb
```

Only in a clean VARUNA checkout on `main`, update with `git pull --ff-only origin main`. Stop if Git reports divergent history.

## Install the build dependencies

Install ROS 2 Jazzy and the development tools using the [official Ubuntu instructions](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html). Start a fresh shell in the VARUNA root without sourcing another rover workspace.

```bash
source /opt/ros/jazzy/setup.bash
echo "$ROS_DISTRO"
sudo apt update
sudo apt install ros-dev-tools python3-opencv python3-numpy python3-flask python3-serial
```

If rosdep has never been initialized on this machine, run `sudo rosdep init` once. Update its database as your normal user.

```bash
rosdep update
rosdep install --from-paths src --ignore-src --rosdistro jazzy --skip-keys opencv-python -y
```

The [Python manifest](../src/py_pubsub/package.xml) lists `opencv-python`. The commands above install Ubuntu's `python3-opencv` first and skip just that key. Resolve any other missing dependencies before building. The [C++ targets](../src/cpp_pubsub/CMakeLists.txt) require both `geodesy` and `geographic_msgs`.

## Build and verify

Run from the workspace root. `colcon list` should find `cpp_pubsub`, `my_launch`, `openvino_cone_detection` and `py_pubsub`.

```bash
python3 scripts/check_workspace.py
colcon list
colcon build --symlink-install
```

After a successful build, open a fresh terminal in the same directory and source the environment. Repeat the sourcing step in each terminal used for ROS commands.

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 pkg prefix my_launch
ros2 pkg executables cpp_pubsub
ros2 launch openvino_cone_detection openvino_cone_detection.launch.py --show-args
```

The launch package prefix should resolve inside the intended workspace. The C++ executable list should include `2ps4`, `ps4_abex` and `rado_final`. The last command lists detector arguments without starting camera capture.

To run the packaged tests and inspect failures, use the [colcon test workflow](https://colcon.readthedocs.io/en/released/user/quick-start.html).

```bash
colcon test
colcon test-result --verbose
```

Most tests here are lint checks. Record build and test failures separately from hardware observations.

## Add the runtime components you need

| Feature | Dependency | How to check |
| --- | --- | --- |
| Gamepads | `joy` | `ros2 pkg executables joy` should list `joy_node` |
| NMEA GPS | `nmea_navsat_driver` | `ros2 pkg executables nmea_navsat_driver` should list `nmea_serial_driver` |
| ESP32 bridges | [micro-ROS Agent for Jazzy](https://github.com/micro-ROS/micro_ros_setup/tree/jazzy) | `ros2 pkg executables micro_ros_agent` |
| LD19 | [LD19 driver](https://github.com/ldrobotSensorTeam/ldlidar_stl_ros2) in its own workspace | `ros2 pkg prefix ldlidar_stl_ros2` |
| Camera and science servers | OpenCV, NumPy, Flask, pyserial | `python3 -c "import cv2, numpy, flask, serial"` |
| Cone detector | [OpenVINO Python runtime](https://docs.openvino.ai/2026/get-started/install-openvino/install-openvino-pip.html) and both model files | `python3 -c "import openvino"` |

For the gamepads and NMEA receiver, install the packaged drivers when needed.

```bash
sudo apt install ros-jazzy-joy ros-jazzy-nmea-navsat-driver
```

For a separately built driver, source its install script after Jazzy and before the VARUNA overlay. The team's LD19 checkout uses `source ~/ldlidar_ros2_ws/install/setup.bash`. Confirm the driver revision builds on Jazzy before relying on it.

Use the same Python environment for building and running the detector. Its [node](../src/openvino_cone_detection/openvino_cone_detection/openvino_cone_detection_node.py) imports `Core` from `openvino` with a fallback to `openvino.runtime`. The [models directory](../src/openvino_cone_detection/models/) contains `yolov8s_cone_fp32.xml` and `yolov8s_cone_fp32.bin`. Keep them together.

## Troubleshooting

| Symptom | First check |
| --- | --- |
| Package exists but an old launch file runs | Inspect `ros2 pkg prefix my_launch`. Open a new shell and source only the intended overlays. |
| A serial port is busy | Check the [resolved device](HARDWARE.md#serial-devices) and close its serial monitor or duplicate agent. |
| Reset command fails after touching the board | The reset modules have import-time side effects and lack `main()`. See [launch limitations](LAUNCH.md#before-a-hardware-launch). |
| Camera stream is blank | Check the [USB paths](HARDWARE.md#camera-ports) and which process owns each camera. |
| No scan reaches RADO | Compare the driver topic with `/ldlidar_node/scan` and check QoS using the [topic reference](ARCHITECTURE.md#topic-reference). |
| No science dashboard | Check the ABEX launch path. It still refers to `orion_ws`. |
