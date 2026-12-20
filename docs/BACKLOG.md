# Development backlog

These are actionable findings from the original workspace. Keep fixes small, update relevant documentation and attach bench/simulation evidence before merging.

## Priority 0 — motion and bringup

- [ ] **Command arbitration:** teleop and RADO publish to the same drive/arm topics. Establish one active owner and verify mode changes and safe stops.
- [ ] **Joystick validation:** check axis/button bounds, neutral/deadband, limits and stale commands; test short messages and controller loss.
- [ ] **Stepper stop:** ABEX publishes only when a button is pressed. Confirm the receiver contract and test release/timeout.
- [ ] **Autonomous timing:** RADO control and its drop sequence depend on GPS callbacks. Separate control timing from sensor updates; validate freshness and loss-of-data behavior.
- [ ] **ESP32 reset:** five nearly identical scripts perform I/O at import and lack the registered `main()` entry point. Replace them with one parameterized utility and verify each controller safely.

## Priority 1 — portability and integration

- [ ] Fix the old `orion_ws` dashboard path; install a proper executable and replace brittle fixed startup delays where possible.
- [ ] Share camera configuration and capture logic across the four mission streams; verify each view before removing redundant variants.
- [ ] Disable the Flask debug deployment, define trusted network access, and remove uncalibrated gas estimates or label them appropriately.
- [ ] Complete package metadata and dependencies; validate a clean build on the agreed ROS distribution.
- [ ] Parameterize cone thresholds, frame geometry, navigation limits and goal selection; record test settings and perception results.

## Priority 2 — maintainability

- [ ] Verify the missing firmware, then replace overloaded arrays and Twist fields with typed interfaces where useful.
- [ ] Agree on package/naming conventions and rename only after mapping existing consumers.
- [ ] Add independent unit and simulation tests for joystick, navigation and perception behavior.
- [ ] Add firmware, PCB, wiring and IoT sources when the team provides them; confirm cone model and dataset redistribution rights before public release.

No listed task is marked complete until the team tests it.
