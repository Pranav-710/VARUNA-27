# IRC 2027 mission guide

[Overview and commands](../README.md#launching-the-tasks) · [Competition rules and scoring](COMPETITION.md) · [Setup](SETUP.md) · [Launch profiles](LAUNCH.md) · [Port map](HARDWARE.md) · [ROS interfaces](ARCHITECTURE.md) · [Roadmap](ROADMAP.md)

VARUNA-27 supports the three IRC field missions through four launch sequences: IDMO, ABEx, RADO reconnaissance and RADO autonomous delivery. This guide connects the competition objectives to the existing NUC software, identifies what still has to be implemented or validated, and distinguishes implemented ROS interfaces from the remaining field requirements. This branch contains source descriptions and rulebook requirements, not experimental records or achieved mission results.

**Reference:** [SPROS International Rover Challenge 2027 Rulebook](https://roverchallenge.org/wp-content/uploads/2026/10/IRC-2027-Rulebook.pdf), §§1.8, 2.2–2.3 and 3.0–3.5. The competition officials' latest rulebook, mission briefing and marking sheets take precedence. The task breakdown here is a team engineering guide, not an official scorecard. The software mapping is based on the source in this repository, not a hardware-certified run.

## Mission overview

| Mission | Operator mode | Software profile | Rulebook section |
| --- | --- | --- | --- |
| IDMO | Manual drive and manipulation | [IDMO sequence](../README.md#idmo--instrument-maintenance-and-deployment) | [§3.4, pp. 24–25](https://roverchallenge.org/wp-content/uploads/2026/10/IRC-2027-Rulebook.pdf#page=24) |
| ABEx | Manual science and sampling | [ABEx sequence](../README.md#abex--astrobiology-expedition) | [§3.2, pp. 20–22](https://roverchallenge.org/wp-content/uploads/2026/10/IRC-2027-Rulebook.pdf#page=20) |
| RADO | Manual reconnaissance, then autonomous or declared manual delivery | [Recon](../README.md#rado--reconnaissance) / [Auto](../README.md#rado--autonomous-delivery) | [§3.3, pp. 23–24](https://roverchallenge.org/wp-content/uploads/2026/10/IRC-2027-Rulebook.pdf#page=23) |
| PIMA, BPP and exhibition | Project assessment and presentation | No dedicated launch profile | [§3.5, pp. 25–26](https://roverchallenge.org/wp-content/uploads/2026/10/IRC-2027-Rulebook.pdf#page=25) |

### Common mission readiness

The [competition reference](COMPETITION.md) tabulates the point allocations, field timing, rover limits and operator restrictions. The [general field rules](https://roverchallenge.org/wp-content/uploads/2026/10/IRC-2027-Rulebook.pdf#page=16) describe 8 minutes of setup and a maximum 25-minute mission window, with early termination criteria at 7 and 15 minutes. Plan achievable early scoring actions and account for the 5-minute pack-up window. Field communication requires judge permission; use the approved local link and observe the power-down rules. An externally accessible kill switch is mandatory. Red-marked prohibited areas must be avoided.

Before a mission, reproduce the following checks on a **test bench with motion disabled**. At the event, use the permitted setup window and follow the judge's instructions; this is not permission to test in the competition field.

- [ ] Record the workspace commit, external driver versions, physical board assignments, firmware revisions and launch profile.
- [ ] Confirm the physical kill switch, receiver watchdogs, gamepad neutral positions and safe response to a disconnected link. A stopped ROS process does not guarantee stopped hardware.
- [ ] Source the same ROS overlays in each terminal. Confirm both gamepads, distinct serial aliases, camera paths and installed model files using the [port map](HARDWARE.md).
- [ ] Read the [launch limitations](LAUNCH.md#before-a-hardware-launch). Verify each board individually; timer-based launch startup is not an agent readiness test.
- [ ] Establish one publisher per motion output, check telemetry freshness and confirm the operator can see each required camera. Keep Flask servers on an isolated team network.

Useful **bench checks** from a separate sourced terminal:

```bash
ros2 node list
ros2 topic list -t
ros2 topic info /cmd_vel1 --verbose
ros2 topic info /cmd_vel2 --verbose
ros2 topic echo /joy1 --once
ros2 topic echo /joy2 --once
```

Run the joystick echoes only when the joystick launch is active. With all motion controllers stopped, there should be no active drive or arm publisher; the intended controller should be the only publisher after it starts. Check that the receiver endpoints also exist. On the NUC use `http://127.0.0.1:5000/` for active camera views and `http://127.0.0.1:5002/` for the ABEx science dashboard. From the base station, replace the loopback address with the NUC's address on the approved rover network.

## IDMO — Instrument Deployment and Maintenance Operation

**Objective (§3.4):** Perform precise manipulation at an instrument panel and deploy sample caches, then read and submit the displayed code. Panel height can reach 1.8 m; maintenance caches are under 5 kg, with handles at least 10 cm long and at most 5 cm in diameter. The team chooses the order of subtasks.

Use the [IDMO launch sequence](../README.md#idmo--instrument-maintenance-and-deployment). It starts both gamepads, five ESP32 resets and agents, the IDMO camera server and finally manual control. IDMO does not start GPS, LD19, science telemetry or autonomous navigation.

### Mission stages

**Instrument maintenance (§3.4.1)**

The objective is to manipulate the instrument itself. The rules allow an assortment of panel actions rather than a fixed list or fixed order. The rover must approach the panel, reach the particular control being addressed, operate it correctly and leave it in the required state. Cache transfer adds a manipulation sequence: collect the cache, transport it, open the specified drawer, place the cache inside and close the drawer.

| Manipulation group | Required physical interaction | Software interface |
| :--- | :--- | :--- |
| Translational | Reach the target, grasp a handle, move a drawer or latch | Arm Twist through `2ps4` |
| Rotational | Turn a knob, change a switch orientation or operate a latch | Arm Twist through `2ps4` |
| Precise positioning | Press a button, manipulate the panel joystick or connect a plug | Manual arm positioning and camera feedback |
| Payload transport | Carry a cache from pickup to panel | Manual drive and arm |

These categories are a way to organise the software/control requirements, not additional official subtasks. The code does not implement a panel coordinate system, inverse kinematics, force feedback or joint-addressed task macros.

**Instrument deployment (§3.4.2)**

Deployment involves retrieving the assigned components, transferring them to the designated spots, orienting them as required and making the visible pattern/code available to the base station. Both the stipulated placement and correct code submission are necessary for this leg to be complete. Use the camera view to identify the code; the current system does not decode it automatically. The official briefing defines the actual pattern and placement.

### Task-to-software mapping

| Field subtask | Current software support | Evidence / remaining work |
| --- | --- | --- |
| Move the rover to the panel | `2ps4` drive on `/cmd_vel1`; live cameras | Check slow approach, visibility and stopping distance. |
| Retrieve and transport a cache | `2ps4` arm on `/cmd_vel2` | Validate receiver mapping, grip, reach, load and secure transport. |
| Open and close a drawer or panel; work latches | Modified arm axes and video on port 5000 | Validate motion directions, joint limits and usable views of the end effector. |
| Press buttons, turn knobs, move switches and a joystick | Manual arm control | Test precision and force at each mock-up; no dedicated scripted manipulation is present. |
| Mate the plug and socket | Manual arm and camera feedback | Test alignment using a safe unpowered mock-up; no insertion-specific controller is implemented. |
| Deploy caches in specified positions/orientations | Manual drive and arm | Record placement accuracy, orientation and release. |
| Read the code/pattern | Four live camera views | Confirm legibility at working distance; operator transcribes the code. No OCR or automatic submission. |

### Code path and controls

[Gamepads](../src/my_launch/launch/joy2.launch.py) publish `/joy1` and `/joy2`. [Manual controller](../src/cpp_pubsub/src/ps4_combined.cpp) publishes the two Twist commands. [IDMO launch](../src/my_launch/launch/idmo_launch.launch.py) starts the board bridges and [IDMO video](../src/py_pubsub/py_pubsub/camfeed_idmo.py) streams four cameras if present.

| Pad / input | ROS command field |
| --- | --- |
| Drive axis 1 / axis 3 | `/cmd_vel1`: `linear.x` / `angular.z` |
| Arm, no modifier: axis 1 / axis 3 | `/cmd_vel2`: `linear.x` / negative `angular.z` |
| Arm button 0 + axis 1 | `linear.y` |
| Arm button 1 + axis 1 | `linear.z` |
| Arm button 2 + axis 1 | `angular.x` |
| Arm button 3 + axis 1 | `angular.y` |

These are raw ROS field mappings, not verified joint assignments or actuator units. Multiple arm modifiers can set multiple fields. Verify actual button numbering, permitted combinations and stop behavior with the receiving firmware. The IDMO cameras expose `/` and `/video/<camera_name>`.

### IDMO completion checklist

- Retrieve the assigned cache and place it in the correct drawer, leaving the drawer closed if instructed.
- Achieve the requested state of each assigned panel control; do not assume that commanding an arm axis constitutes a completed panel action.
- Position and orient deployment components per the briefing, then read and submit the required code from the video.
- Stop or secure the mechanism between actions as appropriate. Actual arm joint assignments, end-effector capability and firmware limits must be confirmed before field use.

The mission allocation is **250 points**; the supplied rulebook does not specify individual points for each maintenance action.

## ABEx — Astrobiology Expedition

**Objective (§3.2):** Investigate sample sites for habitability and evidence of life. Carry out rover-based tests including a life-detection assay, collect and document samples (including rock capability), and leave a sealed uncontaminated cache for later recovery. A soil sample is taken at ≥10 cm depth and sample mass is ≥10 g. Submit the mission findings with supporting images within 30 minutes, maximum five pages excluding photographs, in digital and printed form.

Use the [ABEx launch sequence](../README.md#abex--astrobiology-expedition). The [ABEx launch](../src/my_launch/launch/abex_launch.launch.py) requests the five serial bridges, GPS, video and science dashboard. A heading publisher and the science data publisher must be provided by the corresponding hardware. It does **not** launch the LD19.

### Science workflow (§3.2)

The mission has connected scientific and physical deliverables. A measurement has meaning only when it can be associated with the location, sampling method and conditions in which it was obtained.

| Work package | Requirement from the rulebook | Relation to VARUNA |
| :--- | :--- | :--- |
| Science plan (before finals) | Submit a poster science plan about a month ahead of the event and present it by recorded video, using the official submission instructions. | The team's science methodology is independent of the ROS launch. |
| Site selection and survey | Be capable of investigating multiple sites, including rock samples, and explain the site selection using relevant Martian biosphere context. | Cameras, GPS and heading provide situational information. |
| Site context | Provide wide-angle site imagery, direction, scale, position, elevation and accuracy; provide the focused scaled close-up as well. | The Lenovo crop and overlay assist capture but do not supply a site scale, camera calibration or image archive. |
| Environmental analysis | Characterise the soil and atmosphere, including subsurface temperature, moisture/humidity, pH and atmospheric pressure; select the additional tests that fit the field time. | Live science array and dashboard; these do not validate the sampling method or measurement accuracy. |
| Life detection | Carry at least one chosen assay or instrument for detecting life and perform the relevant analysis on the rover. | No dedicated assay publisher, acquisition sequence or interpretation logic is present in the active NUC source. |
| Sampling and cache | Obtain the required mass/depth without contamination, seal the cache and deposit it for later RADO retrieval. | Teleoperation publishes drive, arm and stepper commands; there is no sample-depth or mass feedback in the current NUC interfaces. |

The mission allocation is **300 points**, with the advancement distinction explained in [competition scoring](COMPETITION.md#scoring-and-rounds).

### Task-to-software mapping

| Field subtask | Current software support | Evidence / remaining work |
| --- | --- | --- |
| Survey and select sample sites | `ps4_abex` drive, camera streams, GPS location | Assign site IDs and record the rationale and position of each site. |
| Document site context | Lenovo camera overlay with GPS, altitude and yaw | The rulebook expects a panorama at least 3:1 width-to-height, cardinal directions, scale, elevation and position accuracy. Capture full context; crop/overlay is not a stitched panorama or validated scale. |
| Photograph sample close-up | Live camera feed | Obtain a clear, scaled still image. The server has no dedicated still-image save workflow. |
| Retrieve subsurface soil / rock, seal and cache it | Arm Twist and stepper Int8 control | Demonstrate depth, mass, contamination prevention, closure and deposit. Neither sampling automation nor a depth/mass measurement node is present. |
| Characterize soil and atmosphere | Science dashboard and live ROS array | Verify sensor units, calibration, timestamps and validity at each site. |
| Detect signs of life | No dedicated assay result interface identified | Team to document the chosen onboard assay, controls, results and interpretation. Sensor readings alone do not establish life detection. |
| Prepare mission report | Live data and images for operator records | Maintain a report template and evidence log; no automatic report generation exists. |

The rulebook describes conducting tests on the rover. Confirm any inconsistent references to laboratory analysis with the organisers before planning the science procedure. Follow the rulebook's chemical-handling and no-spill requirements.

### Code path and controls

- [`ps4_abex.cpp`](../src/cpp_pubsub/src/ps4_abex.cpp) sends manual drive and basic arm Twist commands. Arm buttons also send `/stepper_cmd` (`std_msgs/msg/Int8`), with priority 3 → 1 → 2 → 0. It sends no explicit stepper stop on release; verify the receiving firmware's pulse/stop behavior.
- [`camfeed_abex.py`](../src/py_pubsub/py_pubsub/camfeed_abex.py) subscribes to `/fix` and `/imu_data` and serves video, `/gps_data` and `/imu_data`. Press **W** on its webpage to toggle the Lenovo crop and GPS/heading overlay. It starts with an assumed heading of 0 until a reading arrives; the web GPS status is not a fix-quality check.
- [`app.py`](../src/py_pubsub/py_pubsub/app.py) receives `/sensor_data_live`. The [dashboard template](../src/py_pubsub/py_pubsub/templates/index.html) displays the science values. `/api/raw`, `/api/npk`, `/api/bme280`, `/api/mq135` and `/api/status` provide the latest state, not a mission history.

| Arm-pad button index (source comments) | Stepper/LED value |
| --- | --- |
| 3 (Square) | `-1` |
| 1 (Circle) | `+1` |
| 2 (Triangle) | `+10` (LED on) |
| 0 (Cross) | `-10` (LED off) |

The no-button arm mode uses axis 1 → `linear.x` and negative axis 3 → `angular.z`. Confirm physical labels and outputs on the bench.

### ABEx dashboard workaround

If the launch log shows the old `orion_ws/src/py_pubsub/py_pubsub/app.py` was not found, and the dashboard is not already running, use a fresh sourced terminal **from the root of this checkout**:

```bash
python3 src/py_pubsub/py_pubsub/app.py
```

This invokes the actual file with its neighboring template. Do not start a duplicate server. The current Flask application runs with debug mode on port 5002, so use only on the isolated development/team network. Resolving that launch path and disabling debug mode remain code changes for a later revision.

### Science and site checks

```bash
ros2 topic echo /fix --once
ros2 topic echo /imu_data --once
ros2 topic echo /sensor_data_live --once
ros2 topic hz /sensor_data_live
```

The science message needs at least eleven values in this order: MQ135 raw, temperature, humidity, pressure, soil moisture, soil temperature, soil conductivity, soil pH, nitrogen, phosphorus and potassium. Compare against `/api/raw`. Placeholder gas conversions are not measured gas concentrations; the connection timestamp can update even for a short array. Verify units and calibration before interpreting or reporting readings. Ensure GPS status, covariance and heading are valid rather than just visible.

### ABEx report requirements

The report is a distinct post-mission deliverable. Prepare its structure ahead of the mission so the actual observations can be added within the time limit. A logical report organisation is:

| Section | Information to collect during the mission |
| :--- | :--- |
| Site selection | Site identifier, context images, position/accuracy, stratigraphy and the reason for selecting that site |
| Sampling | Sample identifier, collection method, depth/mass, contamination controls and sealed cache location |
| Instrumentation | Onboard methods, units, control procedure and the distinction between a raw reading and a derived value |
| Findings | Actual observations, relevant images, scientific interpretation, confidence/limitations and relationship to habitability |
| Submission | Digital and printed report, no more than five pages excluding photographs, within 30 minutes of finishing |

The rulebook permits report submission even if a field component was unsuccessful. It does not require a separate oral presentation of this mission report. No readings, assay outcomes, sample masses, field images or experimental records are published here. The report is completed by the team from genuine observations.

## RADO — Reconnaissance and Autonomous Delivery Operation

**Objective (§3.3):** Locate objects across terrain within 500 m of base, register their positions and deliver them to designated targets. Reconnaissance has 10 minutes and delivery has 15 minutes; spare reconnaissance time does not carry over. Autonomous delivery is needed for full delivery credit, while declared manual delivery earns half the relevant delivery points. Pickup can be manual.

### Payloads and destination requirements

Section 3.3 describes graspable tools, supply containers, rocks and other objects. An object can have a mass up to 5 kg, a grasping diameter up to 7 cm and bounding dimensions up to 40 × 40 × 40 cm. The actual object images and marker information are supplied by the organisers. The terrain may include sand, loose rocks, slopes, drops and mandatory passages. Routes and delivery order are flexible only where the official mission instructions permit.

| Phase | What the team must establish |
| :--- | :--- |
| Reconnaissance | Object identity, photographic evidence and geographic location; optional single-object storage |
| Collection | Correct object and secure possession using the permitted pickup method |
| Destination assignment | Issued coordinates, marker colour or both, including any compulsory route constraints |
| Delivery | Correct release location and proximity to the designated target |
| End of operation | Any required stored object returned to the base station, as instructed |

The mission allocation is **250 points**. Scoring depends on locating and handling the correct objects and final placement relative to the assigned destination. No object locations, colours or individual scoring weights are assumed here.

### Reconnaissance

Use the [Recon launch sequence](../README.md#rado--reconnaissance). The [sensor launch](../src/my_launch/launch/rado_sensors.launch.py) requests five board bridges, external LD19 and NMEA GPS. The [Recon camera server](../src/py_pubsub/py_pubsub/camfeed_recon.py) displays four live feeds and the latest GPS data through `/gps_data`. `2ps4` provides manual drive and manipulation using the IDMO mappings.

| Field subtask | Current software support | Evidence / remaining work |
| --- | --- | --- |
| Survey terrain and locate objects | Manual controller and live cameras | Plan a survey sequence; the active code has no mapping or automatic object inventory. |
| Record object photo and location | GPS view, covariance and live video | Record each image, coordinates and uncertainty together. Rover coordinates may differ from the actual object position. No automatic geotagging or photo saving is available. |
| Optional collection of one object | Manual arm / drive | Store at most one object in the rover cache, not in the gripper, and do not deliver during this stage. Validate secure storage. |
| Prepare for delivery | Operator's object/location record | Verify target marker, assigned coordinates, constraints and delivery mode. No scouting before the mission. |

Keep the actual object record separate from the source repository until it is reviewed. It should connect the object's identifier and photograph to measured coordinates, position uncertainty, destination/marker and whether it was stored. A GPS reading at the rover's position is not necessarily the object's location.

Check the actual scan and GPS before using them:

```bash
ros2 topic echo /fix --once
ros2 topic echo /imu_data --once
ros2 topic info /ldlidar_node/scan --verbose
ros2 topic hz /ldlidar_node/scan
```

If `/ldlidar_node/scan` is missing, check the driver's actual topic name, QoS, cropped field of view and orientation. The heading source is not launched as a separate NUC node here; confirm the intended ESP32 or external source publishes it.

### Autonomous delivery

Use the [Auto launch sequence](../README.md#rado--autonomous-delivery). Delivery requires the correct object, target and placement, not just detection of any cone. The rulebook requires prior delivery-mode declaration and judge notification on each entry into autonomy. While autonomous, observe video and telemetry only; no team commands may be transmitted. Red no-go markers are not delivery targets merely because the model has a red class.

#### Manual-to-autonomous handoff (development procedure)

1. After any permitted manual pickup, bring the rover to a verified safe stop with the object secured. Stop `2ps4` and `joy2.launch.py`. Do not assume Ctrl+C neutralizes the receivers.
2. Keep `rado_sensors.launch.py` running, avoiding a duplicate GPS, LiDAR, reset or agent process. Stop `rado_recon.launch.py` so both port 5000 and USB camera port 3 are released.
3. Start `rado_auto.launch.py`. Confirm the three remaining camera feeds and the detector's model load and detections. Use the bench checks below before the autonomous interval.
4. Verify the actual target cone class, GPS coordinates (WGS 84 decimal degrees), obstacle constraints and single-controller ownership. Agree on the goal-entry/start procedure with the judge before the autonomous run. The current executable is interactive and starts processing as soon as its input is complete; there is no explicit arming gate. Do not type new goals, issue ROS commands or change modes remotely during autonomy.
5. Run `rado_final` only in the permitted start procedure after the required safety checks. If the code cannot comply with the judge-approved handoff, use a permitted alternative delivery mode until it is revised. Monitor without transmitting commands. Handle failures under the official intervention procedure.

The same Recon stack can be used for declared manual delivery instead. Do not start `rado_final` alongside it.

#### Controller sequence

The [Auto launch](../src/my_launch/launch/rado_auto.launch.py) starts [Auto video](../src/py_pubsub/py_pubsub/camfeed_auto.py) and the [detector launch](../src/openvino_cone_detection/launch/openvino_cone_detection.launch.py). USB port 3 is reserved for vision; the detector publishes `/cone_coordinates`. The separate [RADO controller](../src/cpp_pubsub/src/rado_final.cpp) prompts for one destination's cone class and latitude/longitude before creating subscriptions.

```mermaid
flowchart TD
    Input["One GPS goal + cone class"] --> GPS["Navigate to goal"]
    GPS -->|Distance below 1 m| Search["Search for cone"]
    Search -->|Matching detection| Align["Center cone"]
    Align -->|Alignment within tolerance| Approach["Final approach"]
    Align -->|Detection lost| Search
    Approach -->|Detection lost| Search
    Approach -->|Minimum scan <= 0.5 m| Drop["Stop drive and execute timed drop"]
    Drop --> End["Controller shuts down"]
```

| Stage | Source behavior | Verification needed |
| --- | --- | --- |
| GPS navigation | Convert fixes to UTM; heading error steers drive; obstacle threshold 1.5 m | Check GPS validity, UTM zone, compass sign, stale data, stop behavior and collision-free routes. The avoidance branch still commands forward motion. |
| Search | Rotate to find a selected class near the goal | Confirm lighting, detector field of view and no-go restrictions. |
| Align | Choose matching detection closest to x=320 px; within 75 px counts as aligned | Verify actual camera width, axis orientation and error tolerance. |
| Approach | Move forward and correct heading using cone pixel error; stop at the minimum scan distance of 0.5 m | A scan minimum from an unrelated obstacle can trigger the drop. Validate obstacle attribution and safe approach distance. |
| Drop | `/cmd_vel2`: angular.x positive for 4 s, stop 2 s, linear.y positive for 4 s (the source contains a double negative), stop 2 s | Confirm actual shoulder/gripper direction, limits and release. Timings depend on GPS callbacks; no object/release feedback or autonomous repeat exists. |
| Finish | Log completion and shut down after the timed sequence | Verify physical delivery, placement error and final stop; a success log alone is not proof. No multi-goal scheduler or autonomous pickup is present. |

Input menu: 1 yellow, 2 blue, 3 orange, 4 large orange, 5 red, 6 green, 7 other, 9 any class. Choose only a permitted assigned marker. The detector's defaults are CPU, all classes and a requested 640 × 640 capture. It uses a 0.018 confidence threshold, non-maximum suppression and a stability filter requiring three matches within five frames. Those are source defaults, not measured detection quality. The [ROS interface reference](ARCHITECTURE.md#cone-detections) explains the four-value groups in the detector output.

#### Bench checks before starting autonomous motion

```bash
ros2 topic info /cmd_vel1 --verbose
ros2 topic info /cmd_vel2 --verbose
ros2 topic echo /fix --once
ros2 topic echo /imu_data --once
ros2 topic hz /ldlidar_node/scan
ros2 topic echo /cone_coordinates --once
```

Check producer and subscriber type/QoS, real update rates and the correct cone in view. Four zeros in the cone array means no accepted detection. The controller does not enforce freshness or validity for GPS, heading and LiDAR; initial cached values can be misleading, and LiDAR geometry is assumed rather than checked. Do not engage powered autonomous field trials until sensor failure handling, independent receiver timeouts, collision avoidance and arm stops are tested. Set up all monitoring before entering autonomous mode.

### Delivery data flow

| Input | Producer | Controller use | Connection to mission requirement |
| :--- | :--- | :--- | :--- |
| Destination | Operator input before autonomy | Convert the entered latitude/longitude to UTM | Reach the assigned general location |
| `/fix` | NMEA GPS | Convert current position, advance navigation and arm sequence | Report rover position and progress |
| `/imu_data` | External heading publisher | Convert integer heading from degrees to radians | Compare rover direction with goal bearing |
| `/ldlidar_node/scan` | External LD19 driver | Split ranges in half and calculate nearest distance | Avoid obstacles and estimate approach stop condition |
| `/cone_coordinates` | OpenVINO node | Select accepted class and pixel location | Identify and centre an allowed destination marker |
| `/cmd_vel1` / `/cmd_vel2` | `rado_final` | Publish drive / arm commands through ROS | Move, stop and execute the timed release |

The source implements a single-goal GPS-to-cone approach. It does not autonomously identify mission payloads, pick them up, sequence several destinations, enforce prohibited-zone geometry or verify placement. Treat those as integration requirements, not completed features.

## PIMA, BPP and exhibition

These assessments have no dedicated controller or launch file in the current repository. Their respective allocations are PIMA **100 points**, BPP **50 points**, and exhibition **50 points**. Refer to §3.5 and the separate organiser instructions for submission and presentation details.

| Assessment | Suggested project evidence to prepare |
| --- | --- |
| PIMA — project implementation and management | System architecture, design decisions, responsibilities, schedule, manufacturing and integration history, verification matrix and lessons learned. |
| BPP — business and partnership plan | Rover-specific use case, value proposition, budget, stakeholder research and documented industry/academic partnerships. |
| Rover exhibition | Approved rover photographs, subsystem explanations, safe demonstrations and team banners. The exhibition is mandatory. The rubric splits its 50 points into 30 for banners/showcase and 20 assessed by the audience, academia or judges. The rulebook encourages up to two 3 ft × 6 ft standees. |

The 2027 rulebook also permits an optional Buddy Micro Rover (§2.2). No dedicated Buddy Micro Rover package or launch profile appears in the current active workspace. Add it only once its actual design and role are confirmed.

## Documentation and verification

This guide records the published rules and the observable software interfaces. No experimental measurements or test reports belong on `main` before team review. Keep development evidence, provisional configurations and unreviewed firmware on separate branches. Use the [development roadmap](ROADMAP.md) for outstanding requirements, and obtain approval before moving reviewed information into the public main branch. Do not commit private competition submissions or credentials.
