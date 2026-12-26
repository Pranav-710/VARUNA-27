# VARUNA-27 Ground Control

A mission-first, local web server for the IRC 2027 base station. Uses the published VARUNA-27 repository as its reference, not a replacement ROS workspace.

**Reference:** [Pranav-710/VARUNA-27](https://github.com/Pranav-710/VARUNA-27), main at `e4da386f0151cdde0cbd29adaf789b900f653876`. The dashboard does not modify GitHub or the NUC's existing workspace. See [Source audit](SOURCE_AUDIT.md) for the verified code mappings and remaining runtime checks.

## 1 · Run on your base-station laptop

Requirements: Linux, Python 3.10 or later, OpenSSH client, web browser. No Flask, npm, build tool, ROS installation, or third-party Python packages are required on the base station.

Extract this archive, open a terminal, and run:

```bash
cd varuna-ground-control
chmod +x start.sh
./start.sh
```

Open **http://127.0.0.1:8088**. Use `./start.sh --port 8090` if 8088 is already occupied.

The app begins in a clearly labeled, functional **simulation**: the RADO Recon training stack is already prepared. All values are synthetic and no SSH connection or real camera footage is provided. Try mission switching, subsystem start/stop, goal preview, logs, and controller confirmations here first. Select Stop managed stack in the Mission planner before switching between incompatible camera profiles.

The actual server binds only to localhost and is for one trusted base station. **Do not publish or expose it to the internet.**

## 2 · Authenticate the NUC

Connect your laptop to the rover's trusted network.

```bash
ssh rover@192.168.1.25
```

Verify the host fingerprint with the NUC/team before accepting it. Exit the session. If the NUC prompts for a password, you can enter it directly in the new optional SSH password field. Leave it blank to use an existing SSH key. Setting up a key is optional (and recommended for everyday use); if you need one, create one only if you do not already have a suitable key, and install the public key on the rover account you are authorized to use:

```bash
ssh-keygen -t ed25519
ssh-copy-id rover@192.168.1.25
ssh -o BatchMode=yes rover@192.168.1.25 hostname
```

Use your usual SSH agent for a passphrase-protected key. Password authentication supplies a single response to OpenSSH through a private, temporary local socket (or an authenticated one-use loopback socket when Unix sockets are unavailable); the password is not written to a file, passed as a command-line argument or environment value, or retained in the connection configuration. Enter it again on reconnect. The helper is removed after the attempt. Password login requires OpenSSH 8.4+ (SSH_ASKPASS_REQUIRE support), and a verified host key. Host key checking is strict; do not disable host authentication to work around connection errors. Use only on the local base station and a trusted rover network.

### If terminal SSH works but the dashboard says permission denied

A running Python process does not reload its backend when the files change. Stop the previous dashboard safely, then run `./start.sh --port 8090` from this project directory. The terminal must print `[4.2-aurora]` and the connection form must show **Password login available · backend 4.2-aurora**. Open http://127.0.0.1:8090, enter the same verified address, port and password as terminal SSH, and connect. The updated connection error distinguishes a password missing from the backend, a password not supplied by the local helper, and an SSH rejection after the helper supplied it. No change to NUC SSH configuration is required to use this updated build.

In the UI, click **Connect to NUC** to open the dedicated rover connection page. Enter the address and workspace; ROS distribution, domain, port and extra overlays are folded into Advanced settings. Use the connection status panel for feedback. Defaults are examples, not verified addresses:

| Setting | Default |
| --- | --- |
| Target | rover@192.168.1.25 |
| Workspace | ~/Varuna-27 |
| ROS distro | jazzy |
| ROS domain | 0 |
| SSH port | 22 |

Change the settings to match the live NUC. If micro-ROS or LD19 lives in a separate built workspace, add its setup.bash path in Extra driver overlays, one per line, for example `~/ldlidar_ros2_ws/install/setup.bash`. The gateway sources ROS, then those driver overlays, then the VARUNA workspace.

On the NUC, Python 3 and the actual built ROS workspace are required. Ensure rclpy, rosidl_runtime_py, sensor_msgs, geometry_msgs, std_msgs and nav_msgs are available; they support the read-only sampler. Required mission drivers are listed in the repository's [setup guide](https://github.com/Pranav-710/VARUNA-27/blob/main/docs/SETUP.md). Check aliases and actual firmware/device assignments before bringing up hardware.

## Aurora 4.2

- Midnight indigo surfaces with violet, blue and teal accents. No external visual assets or new frontend dependencies.
- Operations has a circular sensor-frame LiDAR view, 4 distance rings, degree markings, and zoom. The ROS sampler still sends bounded Cartesian measurements from the original scan topics. +X is up, +Y is left. The plotted points are individual sampled returns, never interpolated objects. Amber means a measured return is within 1.5 m; the outlined dot identifies the closest displayed sample. The nearest-return metric still uses the minimum of the full scan.
- The rotating sweep is a cosmetic animation, not a measured scanner azimuth or timing signal. It disappears when no fresh returns are available, outside LiDAR mode, or with reduced-motion enabled. All measurement timing and safety logic are unchanged.
- Topic monitor retains Studio's 290 px wide columns, 245 px compact columns, horizontal scrolling, tall message areas and focus mode.
- Training previews are independent simulations. No rover credentials, ROS commands or camera data are sent from previews.

## 3 · What's new in 4.0 Pulse

- **Partial-hardware launch:** the exact audited repository launch files may be attempted with missing serial aliases or USB camera paths; missing hardware is an advisory logged with the launch. The launch file itself may exit or its children may fail, particularly reset scripts. The panel reports process state, not proof of functioning hardware. Missing workspace setup, overlapping processes, occupied camera port 5000, active controllers, external controller publishers, and unavailable ROS graph for reset-bearing launch files remain blocking conditions.
- **Best-effort preparation:** mission infrastructure starts independently; missing/conflicting or failed standalone services appear in the operation report without rolling back working services. Retry after fixing hardware; it will leave already-running services intact. No controller starts automatically. A later stop request cancels queued starts/preparations and interrupts the remaining preparation loop.
- **Live delivery:** the NUC read-only sampler and gateway target 250 ms snapshots (4 Hz), with graph discovery at 500 ms and host health at 3 seconds. The local server sends the newest snapshot via Server-Sent Events; a shared serializer serves both tabs. The browser falls back to bounded HTTP polling on a disconnected stream. When the cockpit loads camera feeds, it switches to polling to reserve HTTP connections for commands. Keep only one cockpit and one topic-monitor tab when loading four MJPEG feeds.
- **Measurements:** SSH round-trip time measures the application heartbeat/pong (not ICMP, video, or motor-control latency). State age measures time since the base station received a gateway snapshot; it does not account for unknown one-way network delay. Update rate is measured browser delivery, not the ROS publisher rate. Trend plots use only received data (training charts are explicitly synthetic). Actual throughput depends on Wi-Fi, NUC load, ROS and camera frame sizes.
- **UI:** searchable quick navigation (Ctrl/Cmd+K), launch search, operation reports, connected-state animation, full-screen video, rolling CPU/RTT trends, responsive dense topic cards with copy/JSON export, focus and compact modes. Reduced-motion preferences disable nonessential transitions.

The topic monitor remains read-only and can watch up to 32 discovered topics. A 64 KB combined watched-payload budget per snapshot and adaptive per-topic serialization protect the command channel; large messages are previews, not full bag recording. Original ROS node rates and launch files are not changed.

## 4 · Workflows

- **Operations:** mission tabs, active services, NUC status, GPS and heading, live LiDAR points, local GPS track, selectable camera display, readiness and activity. GPS track is a relative local plot, not a geographic basemap or route planner.
- **Mission planner:** prepares only background infrastructure. Select one controller, separately unlock and confirm it. RADO Auto supports the cone menu and goal latitude/longitude; Preview on GPS plot does not send a goal to the NUC.
- **Vision:** load the actual MJPEG streams on NUC port 5000 through an encrypted SSH local forward. Four camera views in IDMO, ABEX or RECON; three in AUTO, because USB port 3 belongs to the OpenVINO detector. Inspect actual cone arrays and their class labels.
- **Science:** receives the first 11 fields of valid `/sensor_data_live` messages directly from ROS. Stale, short or non-finite samples are not presented as valid. Derived gas concentration estimates are intentionally omitted because calibration is unverified.
- **Hardware:** independently start/stop five agents and the serial, joystick, camera, LiDAR and detector processes. A board reset is a separate explicitly confirmed action. A present Linux device does not prove firmware health.
- **Launch files:** run and stop the seven source-derived ROS launch entry points directly in your configured workspace, with exact commands, confirmation, logs and conflict checks. Stop existing overlapping standalone services first (in training, start with Stop managed stack).
- **ROS graph:** quick discovery of nodes, topic types and endpoint counts, plus compact known-topic samples.
- **Topic monitor:** opens `http://127.0.0.1:8088/topics` in a separate tab. Discover all topic names in the ROS domain, filter topics/nodes, select up to 32 topics (or add filtered topics with **Watch shown topics**) in responsive columns, inspect typed message previews, measured receive rate, age/count, publisher/subscriber nodes, pause the display, copy JSON or download a snapshot. Watch selection is shared within the current server session. QoS is best effort; retained messages are requested when all discovered publishers offer transient-local durability. Some QoS/type combinations may not produce samples. Message previews are paced and bounded to approximately 64 KB total watched-value JSON per sampler snapshot (plus metadata); when many watches are selected, previews serialize less often. Large arrays are bounded and truncated; this is not a full raw recorder or image viewer. ROS sampler subscriptions appear in subscriber counts. Demo/HTML preview values are synthetic summaries (not full ROS messages).
- **Diagnostics & logs:** built-in diagnostic commands and managed job logs. Unrestricted remote shell is optional. No PTY, interactive sudo or password prompts.

### Direct launch commands

| Launch | Exact command |
| --- | --- |
| Gamepads | `ros2 launch my_launch joy2.launch.py` |
| IDMO | `ros2 launch my_launch idmo_launch.launch.py` |
| ABEX | `ros2 launch my_launch abex_launch.launch.py` |
| RADO sensors | `ros2 launch my_launch rado_sensors.launch.py` |
| RADO recon | `ros2 launch my_launch rado_recon.launch.py` |
| RADO auto | `ros2 launch my_launch rado_auto.launch.py` |
| Standalone detector | `ros2 launch openvino_cone_detection openvino_cone_detection.launch.py` |

Preparing a mission with already-running launch wrappers skips their covered components; check child health separately. Launch wrappers reserve known component resources, including mutually exclusive camera servers and shared camera port 3. Board-reset launches require confirmation, a live sampler graph without detected controller publishers, and physical isolation. A wrapper running does not guarantee every child started successfully. Use the topic monitor and logs. Externally started jobs are not owned by this server; manually verify that hardware is not in use before startup. No launch is modified or executed during development.

### Mission profiles mapped to the repository

| Mission | Prepared infrastructure | Separate controller |
| --- | --- | --- |
| IDMO | 5 micro-ROS agents, joy2, camfeed_idmo | cpp_pubsub 2ps4 |
| ABEX | 5 agents, joy2, NMEA GPS, camfeed_abex, science sampler | cpp_pubsub ps4_abex |
| RADO RECON | 5 agents, NMEA GPS, LD19, joy2, camfeed_recon | cpp_pubsub 2ps4 |
| RADO AUTO | 5 agents, NMEA GPS, LD19, camfeed_auto, OpenVINO cone detector | cpp_pubsub rado_final |

The GPS command uses the exact alias `/dev/gps`, baud 9600 and GNSS option in the launch files. Agents use `/dev/esp1` through `/dev/esp5`. Reset source maps esp1 to esp32_rst.py, esp2 to esp32_rst1.py, and so on.

The repository documents two legacy bugs: reset console commands import modules that have serial side effects and lack main(), and the ABEX launch references obsolete orion_ws. The mission planner still composes infrastructure from individual executable commands to avoid implicit board resets. Direct Launch Files additionally exposes the original launches without changing them; warnings are shown for their legacy behaviors. The ABEX launch may start its legacy science Flask service; the dashboard itself reads the raw ROS topic instead. The external science and heading publishers still need to be running in your hardware/firmware.

RADO Auto's existing C++ navigation process asks questions through stdin. The gateway validates the class and coordinates and writes exactly three newline-separated values. No automatic target is selected. The exact `/ldlidar_node/scan` topic is required for auto; `/scan` can be plotted but is not substituted for the controller. Actual LiDAR QoS, orientation, device, and safety have not been bench verified.

## 5 · Physical controller and unrestricted SSH opt-ins

By default, live mode allows monitoring and starting mission infrastructure but refuses to start motion controllers. **This is not an actuator power interlock**: even resetting boards or opening serial agents can change hardware state.

Only with actuators safely isolated, a hardware emergency stop, a spotter and the team's verified bench procedure, you may restart the server with:

```bash
./start.sh --allow-motion
```

The UI then requires an explicit motion unlock and a separate confirmation for each start. It checks for fresh inputs and existing publishers on `/cmd_vel1`, `/cmd_vel2`, and `/stepper_cmd`. The read-only sampler checks joystick array sizes/neutral at start and freshness during operation; autonomous operation checks the exact GPS, heading, scan and cone topics. These are best-effort host-side checks, not a safety certification. Raw controller and firmware behavior remains unchanged.

For unrestricted NUC shell commands, restart with `./start.sh --allow-shell`. These commands run as the authenticated NUC user after explicit confirmation. They can bypass all dashboard locks, create independent processes or change files. Use the ordinary terminal for interactive administration.

The server manages existing ROS controller programs, not browser-generated joystick axes. Run joy2 on the NUC with the attached controllers, or configure a separate ROS 2 publisher for base-station-connected pads in the same domain. The dashboard observes /joy1 and /joy2. Direct browser driving/arm publishing and firmware command acknowledgements are not implemented.

## 6 · Architecture

```
Browser (localhost)
       │ HTTP + per-process request token
       ▼
Python base-station server
       │ authenticated OpenSSH session (JSON lines, heartbeat)
       ▼
Python gateway on the Intel NUC
       ├── managed process sessions: agents / cameras / detector / controllers
       ├── read-only ROS sampler: topic values + endpoint discovery
       └── health and process logs
       │
       └── SSH local forward → NUC port 5000 → actual camera MJPEG
```

The gateway is sent with the SSH command; no root daemon is installed. The NUC writes private runtime logs to `~/.cache/varuna-ground-control/logs`. New starts rotate an oversized previous log; monitor disk use in long missions. It keeps a file lock to reject concurrent dashboard gateways. Managed process lifetimes belong to the SSH session. Closing the base server/disconnecting attempts to stop them, including controllers. Use Stop managed stack first when switching modes or leaving.

### Safety limitations

- **STOP CONTROLLERS is a software process stop, not a hardware emergency stop.** It attempts termination of dashboard-owned controller processes and locks new starts. It cannot remove power, verify actuator stop, control firmware fail-safe behavior, or stop externally started jobs.
- A remote heartbeat timeout, SSH EOF or stale required controller inputs triggers best-effort cleanup. If software freezes, a process escapes the session, the OS dies or a firmware board retains its last command, these measures may fail. An independently engineered receiver watchdog and hardware emergency stop are essential.
- The program never sends direct drive, arm, or stepper commands. It does not guess stepper stop semantics or claim the rover is safe.
- If the web server's connection is stale or lost, use the physical emergency stop. The gateway only tracks its own processes. Validate external publishers and USB identity manually before a powered trial.
- Controller warning and repository roadmap items remain open, including raw joystick indexing, stepper release, missing sensor callbacks and autonomy liability. See the repository [roadmap](https://github.com/Pranav-710/VARUNA-27/blob/main/docs/ROADMAP.md).
- Do not use root or expose the dashboard publicly. The server protects its localhost requests with an origin check, Host restriction, and random request token, but is not multi-user authentication.
- The source package and automated simulation/HTTP/OS-process checks were run locally in development. Actual camera rendering, live SSH network behavior, exact NUC dependencies, physical hardware, and motion performance still require your team to verify.

## 7 · Test and troubleshoot

```bash
python3 -m unittest discover -s tests -v
```

Optional offline preview checks (Node.js is only needed for this developer test, not normal operation):

```bash
python3 tests/build_preview.py ../VARUNA-27-preview.html ../VARUNA-27-topic-monitor-preview.html
node tests/preview_check.cjs
```

In development, the 55+ Python tests, offline JavaScript runtime checks, and simulated server event stream were checked without a physical NUC. A 13-frame localhost sample delivered 3.99 Hz (mean spacing 250.5 ms). This is a local synthetic-stream measurement, not an end-to-end rover latency measurement.

Use the UI Hardware view and diagnostics to locate alias or setup failures. The read-only telemetry log shows sampler import/overlay failures. If the NUC camera server is already running outside the dashboard, stop it on the NUC before selecting a conflicting managed profile. If SSH authentication fails, first rerun the BatchMode hostname test. The Git revision shown in Hardware/NUC status is informational; manually compare the actual installed checkout to the reference revision before trusting compatibility.

If your local setup is Humble rather than Jazzy, choose Humble in connection settings. The source repository targets Jazzy; successful ROS build and runtime compatibility are not assured on Humble.
