# Engineering improvement backlog

Priorities are proposed for team review; these items are not implemented yet. The inherited source is preserved so each change can be tested and reviewed separately.

| Priority | Finding | Proposed change / acceptance check |
| --- | --- | --- |
| P0 | Teleop variants and autonomous node share motion topics | Introduce explicit mode selection and a single downstream command owner; verify switching and safe stops. |
| P0 | Joystick callbacks index axes/buttons directly, without size checks or explicit watchdog | Validate message length, neutral/deadband and limits; test malformed input and controller loss. |
| P0 | ABEX stepper publishes on button press but not release | Confirm receiver contract; ensure neutral/stop and timeout prevent stale movement. |
| P0 | RADO control/drop sequence advances via GPS callbacks | Separate periodic control from sensor callbacks, validate sensor freshness and ensure safe behavior when data stops. |
| P0 | Five near-identical ESP32 reset scripts perform serial I/O on import, with missing entry-point main functions | Replace with one parameterized reset command and test on an isolated bench; launch only after the correct alias is identified. |
| P1 | ABEX launch uses old orion_ws path and fixed startup delays | Package dashboard entry point, use launch arguments and process readiness where feasible. |
| P1 | Camera streams embed repeated HTML, hardcoded paths and repeated capture logic | Consolidate shared camera configuration and templates; verify every mission-specific view before removing duplicates. |
| P1 | Dashboard uses debug=True on all interfaces; example gas conversions are not calibrated | Disable debug deployment, define network access controls and display only validated sensor measurements. |
| P1 | Dependencies and package metadata incomplete or placeholder | Reconcile package.xml/setup.py, pin compatible dependencies, verify a clean build and decide project licensing. |
| P1 | RADO and cone detector have hardcoded frame geometry, thresholds and interactive input | Move mission configuration to validated ROS parameters; record test datasets and settings. |
| P2 | Array messages overload units and semantics | Define documented typed interfaces when controller firmware is available; preserve backward compatibility during migration. |
| P2 | Package names and mission files lack consistent conventions | Rename only after current consumers are known; avoid breaking launch scripts unnecessarily. |
| P2 | Only generated ROS lint tests exist for some packages | Add unit, interface and simulation tests for regression coverage. |
| Pending | Missing firmware, wiring/PCB assets and IoT components | Add original team-owned files with documentation and independent bench test results. |

Start with P0 items, one small commit at a time. Do not delete legacy variants before their uses are confirmed.
