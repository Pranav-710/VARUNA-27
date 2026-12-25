# IRC 2027 competition reference

[Mission guide](MISSIONS.md) · [Launch sequences](../README.md#launching-the-tasks) · [Hardware](HARDWARE.md)

This reference summarizes the supplied [SPROS International Rover Challenge 2027 rulebook](https://roverchallenge.org/wp-content/uploads/2026/10/IRC-2027-Rulebook.pdf). It describes competition requirements, not achieved scores, measured specifications or the current rover's compliance. Confirm any updates and task-specific instructions with the organisers.

## Scoring and rounds

The allocations below are from Table 1.2, [page 4 of the rulebook](https://roverchallenge.org/wp-content/uploads/2026/10/IRC-2027-Rulebook.pdf#page=4).

| Qualifiers | Maximum points |
| :--- | ---: |
| SDDR video | 100 |
| SDDR report | 100 |
| **Qualifiers total** | **200** |

| Finals | Maximum points |
| :--- | ---: |
| Astrobiology Expedition (ABEx) | 300 |
| Instrument Deployment and Maintenance Operation (IDMO) | 250 |
| Reconnaissance and Autonomous Delivery Operation (RADO) | 250 |
| Project Implementation and Management Assessment (PIMA) | 100 |
| Business and Partnership Plan (BPP) | 50 |
| Rover exhibition | 50 |
| **Finals total** | **1,000** |

The online qualification score determines selection and helps establish mission-sequence priority; it does not carry forward to the finals (§1.2.4).

Under §3.1, the finals are organised into three elimination rounds, with teams grouped according to the field mission each is attempting that day. Teams that advance complete a different mission in each round. Advancement uses field points rather than assessment/presentation marks. For ABEx, 250 of its 300 allocated points count towards advancement. Overall final placement includes the other applicable points. No subtask-level point values are assumed here; use the official field marking sheets.

## Field schedule

[§3.0, pages 16–17](https://roverchallenge.org/wp-content/uploads/2026/10/IRC-2027-Rulebook.pdf#page=16)

| Milestone | Rulebook timing | Operator implication |
| :--- | :--- | :--- |
| Arrival and briefing | At least 30 min before slot | Be present with the appropriate mission configuration. |
| Setup | 8 min | Have the selected console plan and dependencies ready; power communications only when permitted. |
| Field mission | Up to 25 min | Prioritise completion of scoring subtasks rather than repeated attempts. |
| First scoring gate | 7 min | If no points are earned, the mission is stopped. |
| Progress gate | 15 min | More than 30% of the mission points are required to continue to the full duration. The treatment of exactly 30% is not explicit; confirm with officials. |
| Bonus tasks | After 15 min | Observe the applicable instructions and eligibility. |
| Finish | 5 min to pack up | Shut down communications immediately at mission end and clear the station. |

RADO has its own stage split: up to 10 minutes for reconnaissance, followed immediately by 15 minutes for delivery. Unused reconnaissance time is not transferred. Apply the general timing and scoring gates as directed by the field judge.

## Rover and field constraints

[§1.8, pages 11–12](https://roverchallenge.org/wp-content/uploads/2026/10/IRC-2027-Rulebook.pdf#page=11) · [§2.2, page 13](https://roverchallenge.org/wp-content/uploads/2026/10/IRC-2027-Rulebook.pdf#page=13)

| Requirement | Published limit or condition |
| :--- | :--- |
| Main rover deployed mass | 65 kg per mission |
| Combined fielded rover components | 85 kg across missions |
| Main rover ground footprint | At most 1.5 m long × 1.2 m wide; no height cap |
| Optional Buddy Micro Rover | Below 10 kg; footprint within 45 × 40 cm; no height cap |
| Power | Battery powered; independent of base station power |
| Stand-alone operation | No power or communication tether |
| Emergency isolation | Visible, externally accessible cutoff that stops motion and disconnects battery power |
| Field range | Up to 500 m from the base station |
| Navigation datum | WGS 84 latitude/longitude in decimal degrees |

The deployed rover and all modules it carries count towards its mission mass. The configuration may change between missions. Drones are prohibited for IRC missions (§1.2.1). No physical compliance measurements for VARUNA-27 are included in this document.

## Base station and communications

[§1.8 and §2.3, pages 11–12 and 14–16](https://roverchallenge.org/wp-content/uploads/2026/10/IRC-2027-Rulebook.pdf#page=14)

- Operators work from a base station without direct sight of the rover, relying on live onboard video and telemetry. Public cellular, wireless internet and satellite-internet connections are not permitted.
- The team supplies the communication link and is responsible for its permitted spectrum, approved frequency declaration, interference assessment, channel/band switching and secure operation.
- The base-station antenna is subject to the rulebook's 3 m location and height limits. Antenna tracking cannot rely on direct visual observation of the rover or a camera mounted on the antenna.
- Obtain field-judge permission before enabling communications; turn them off outside the assigned operation. The rulebook provides for a 50% mission-time reduction for violations of its communications power rule.
- RADO autonomous delivery is monitoring-only. No team control messages, new goals or other commands may be sent during the autonomous interval.

The present ROS 2 repository describes onboard topic interfaces and local HTTP streams. It does not document a verified RF installation, licensed spectrum, security configuration or actual achieved communications range.

## Personnel and interventions

[§3.0 and §3.1.1, pages 17 and 19](https://roverchallenge.org/wp-content/uploads/2026/10/IRC-2027-Rulebook.pdf#page=19)

| Role | Rulebook restriction |
| :--- | :--- |
| Base station operators | Up to five team members |
| Field runners | Up to two; stay at least 5 m away during normal operation and out of the rover camera views. Their emergency role includes use of the kill switch. |
| Spectators | No entry into the field, interference, or communication with operators or runners during the mission. |
| Intervention request | Initiated by a base-station operator through the judge; the mission timer continues. |
| Intervention allowance | Two across the finals; the rulebook states one per mission and a 30% penalty on that mission per intervention. |

The text also describes a second-intervention restart condition despite stating a one-per-mission limit; clarify with organisers before applying that provision. Do not reposition the rover during intervention. An emergency stop takes priority over planned task execution.

The rulebook applies penalties additively to the affected mission score, including 10% for each entry into a prohibited red-marked zone. The published weight and size penalties are 10% per excess kilogram over 65 kg and 40% for excess dimensions, respectively. This is a reference to the rulebook, not an assessment of VARUNA's design.

## What constitutes mission completion

| Mission | Required outcome | Related documentation |
| :--- | :--- | :--- |
| IDMO | Successfully complete instructed manipulations; place caches in the specified orientation/pattern and submit the observed code for deployment. | [Controls and operations](MISSIONS.md#idmo--instrument-deployment-and-maintenance-operation) |
| ABEx | Investigate the sites, produce usable scientific evidence, demonstrate the required sample collection and cache handling, and submit the report. | [Science and sampling](MISSIONS.md#abex--astrobiology-expedition) |
| RADO | Locate the objects and document them; complete the pickup/storage/delivery assignments with correct placement, respecting the declared delivery mode. | [Recon and delivery](MISSIONS.md#rado--reconnaissance-and-autonomous-delivery-operation) |
| PIMA | Demonstrate the development and management process to the judges. | [Assessments](MISSIONS.md#pima-bpp-and-exhibition) |
| BPP | Present a plan tied to the actual team's rover and potential partnerships. | [Assessments](MISSIONS.md#pima-bpp-and-exhibition) |
| Exhibition | Participate in the mandatory showcase and explain the rover to the audience and judges. | [Assessments](MISSIONS.md#pima-bpp-and-exhibition) |

Exact object pictures, mandatory terrain, placements, panel details, presentation formats and task-level scoring can be supplied separately by IRC. No assumed task points, coordinates, measured capabilities, test values or results are published in this guide.
