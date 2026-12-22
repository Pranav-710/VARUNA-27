# Integration checklist

Track test results against a commit, hardware revision and operator. Update the [hardware register](HARDWARE.md) when a device assignment is confirmed.

## Before powered motion

- [ ] **Drive and arm** — Verify one command owner, receiver timeout, neutral, controller disconnect, physical stop and direction limits on an isolated bench.
- [ ] **Arm team** — Confirm whether firmware expects `2ps4` or `nuc_2ps4`. Verify the ABEX stepper release and LED command contract.
- [ ] **ROS team** — Measure GPS, heading and scan rates, test dropped inputs and confirm the LD19 forward axis. Decouple the RADO control loop and drop timing from GPS. Validate behavior when either stream stops.
- [ ] **Electronics** — Verify board identities and the RTS/DTR reset sequence with motion disabled. Confirm each serial agent reconnects to the expected board.

## Perception and telemetry

- [ ] Check OpenVINO runtime, camera ownership, model output classes, frame rate, confidence thresholds and end-to-end latency on the NUC.
- [ ] Record the camera paths and confirm all feeds with the detector active. Restrict the web feeds to the operator network.
- [ ] Verify the 11 science fields against firmware. Calibrate sensors and replace the illustrative gas estimates before interpreting concentrations.

## Repository maintenance

- [ ] Add firmware, wiring, PCB and IoT files only when their current revisions are available.
- [ ] Confirm maintainers, licenses, model and dataset rights before redistribution.
- [ ] Extend the source-only GitHub workflow with a Jazzy build and hardware-independent ROS tests.

## Completed in the NUC integration

- [x] Separate the NOIR-26 experiments and generated output from active packages.
- [x] Preserve current mission names and isolate the alternate arm mapping.
- [x] Match the Jazzy LD19 topic and test full-circle and signed scans.
- [x] Repair reset entry points and order each agent after its reset.
- [x] Install the dashboard, share camera handling and label uncalibrated readings.
- [x] Build all four packages on Jazzy and test the offline paths.
