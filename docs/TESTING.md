# Subsystem test checklist

Statuses start as **not tested**. Record date, commit, hardware revision, test result and observed issue. Test outputs with actuators disconnected or motion mechanically isolated first; use the team's verified emergency stop and supervision for powered tests.

| Stage | Check | Pass criterion |
| --- | --- | --- |
| Source | Workspace validation script | Python syntax and package XML pass |
| Build | colcon build | All intended packages build |
| ROS graph | ros2 node list; ros2 topic list -t | Expected endpoints and message types appear |
| Teleop | Observe joy1/joy2 and command outputs | Correct neutral, axes, direction and limits without actuator movement |
| Command ownership | Inspect publisher counts | One active owner for each motion channel |
| Watchdog | Disconnect gamepad or communication on isolated bench | Motion command expires and hardware enters verified safe state |
| ESP32 | Identify board, serial alias, agent and firmware | Each controller is uniquely identified and reconnects as expected |
| Sensors | GPS, heading, LiDAR, environmental messages | Valid data, correct units and freshness verified |
| Vision | Record sample annotated frames | Class mapping, latency and false detections documented |
| Camera streams | Observe mission-specific cameras | Correct camera, frame continuity and acceptable latency |
| Arm | Test limit, neutral and loss-of-command behavior | Verified safe stop and no unintended travel |
| Autonomy | Replay or simulate sensor inputs before field trial | State transitions and stop conditions verified |

Never mark a stage passed solely because a process started or a topic exists. Preserve a small test evidence summary with every significant change. Keep large rosbags and recordings outside Git.
