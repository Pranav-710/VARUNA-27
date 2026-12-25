# Development roadmap

[Overview](../README.md) · [Setup](SETUP.md) · [Launch profiles](LAUNCH.md) · [ROS interfaces](ARCHITECTURE.md)

The NUC source now uses the same five ESP aliases across ABEX, IDMO, RADO sensors and the reset scripts. The next milestone is a repeatable bench startup with actuators isolated.

## 1. Make startup repeatable

| Work item | Evidence to collect |
| --- | --- |
| Fix the [reset commands](../src/py_pubsub/setup.py) | All five entry points have callable `main()` functions. Importing a module opens no serial port. Each command selects the [expected alias](HARDWARE.md#serial-devices). |
| Start agents after successful resets | Disconnect one board. Its agent stays stopped, the failure identifies the port and other boards start independently. |
| Complete the Jazzy dependency declarations | A fresh Ubuntu 24.04 checkout resolves dependencies and builds all four packages. Record external driver and OpenVINO versions. |
| Replace the [ABEX dashboard path](../src/my_launch/launch/abex_launch.launch.py) | The installed dashboard finds its template from any working directory. Debug mode is off and the intended network access is documented. |
| Verify serial and camera identities | Reconnect each device and reboot the NUC. Record the physical labels, paths and firmware revisions in the [hardware register](HARDWARE.md). |

## 2. Verify control before powered trials

- [ ] **Command ownership.** Select a single drive and arm publisher. Demonstrate that switching modes and losing the active controller both produce the agreed stop behavior.
- [ ] **Gamepad input.** Exercise neutral, short arrays, simultaneous buttons and disconnects on both [teleop programs](ARCHITECTURE.md#manual-control). Verify axis limits and stepper release behavior.
- [ ] **Sensor loss.** Test missing, stale and invalid GPS, heading, scan and cone data independently. Record when motion commands stop and what the receiving firmware does.
- [ ] **RADO timing.** Separate control and arm timing from GPS arrival. Pause fixes during each drop phase and confirm the arm cannot continue on a stale command.
- [ ] **Scan geometry.** Confirm the LD19 topic, QoS, field of view and left/right ordering. Test empty scans and an obstacle away from the cone before trusting the final approach logic.

## 3. Validate mission outputs

| Subsystem | Acceptance check |
| --- | --- |
| Vision | Record class errors, false detections and latency on NUC footage. Compare the actual image center with RADO's assumed center and tune thresholds against those measurements. |
| Video | Share camera configuration across profiles and verify every view. Confirm that Auto can stream three cameras while the detector owns port 3. |
| Science | Document field units, reject short or stale arrays and compare the 11 readings with a known input. Label or remove uncalibrated gas estimates. |
| Firmware and wiring | Record receiver mappings for both Twist topics and the stepper commands. Link the tested firmware, wiring and PCB revisions when available. |
| Project metadata | Replace placeholder maintainers and descriptions. Confirm the applicable licenses for the source, model and training data before adding reuse instructions. |

## Record a bench result

Record the commit from `git rev-parse --short HEAD`, hardware and firmware revisions, launch command, expected result, observation and remaining limitation on a separate review branch. Keep experimental outputs, provisional results and unreviewed implementations off `main` until the team has approved them. Keep a failed check open with enough detail for another teammate to reproduce it.
