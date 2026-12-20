# Software architecture

This describes observed source code, not a verified deployed system.

```mermaid
flowchart TD
    Joy["Two joystick inputs"] --> Teleop["cpp_pubsub: 2ps4 or ps4_abex"]
    Teleop --> Drive["/cmd_vel1"]
    Teleop --> Arm["/cmd_vel2"]
    Teleop --> Stepper["/stepper_cmd (ABEX variant)"]
    GPS["GPS /fix"] --> RADO["cpp_pubsub: rado_final"]
    IMU["Heading /imu_data"] --> RADO
    LiDAR["/ldlidar_node/scan"] --> RADO
    Camera["Camera"] --> Vision["OpenVINO cone detector"]
    Vision --> RADO
    RADO --> Drive
    RADO --> Arm
    Drive -. "expected downstream consumers; firmware missing" .-> Agent["micro-ROS / controllers"]
    Arm -.-> Agent
    Stepper -.-> Agent
    Sensors["sensor_data_live"] --> UI["Flask sensor dashboard"]
    Camera --> Streams["Flask camera streams"]
    GPS --> Streams
```

There is no validated command multiplexer in the supplied code. Choose a single drive and arm command owner at a time; do not run teleop and autonomous controllers together until arbitration has been implemented and tested.

## Launch profiles

| Launch file in my_launch | Observed behavior |
| --- | --- |
| joy2.launch.py | Two joy_node instances mapped to /joy1 and /joy2 |
| idmo_launch.launch.py | RESET scripts, camera stream and five serial agents |
| abex_launch.launch.py | RESET scripts, camera stream, sensor dashboard, GPS and five agents |
| rado_sensors.launch.py | RESET scripts, LD19, GPS and five agents |
| rado_recon.launch.py | Recon camera stream |
| rado_auto.launch.py | Auto camera stream and cone-detection launch |

The mission launch profiles do not themselves start all C++ controllers. The ABEX dashboard path references the old `orion_ws` folder. Several launch profiles depend on fixed delays rather than process readiness.

## Autonomous controller

`rado_final` uses a state machine for navigating to a GPS goal, searching/approaching a cone, aligning, final approach and object drop. The controller reads goal coordinates and target cone class through terminal input. It consumes GPS, integer heading, laser scan and cone arrays. Its command cycle and drop sequence update depend on GPS callbacks; review data freshness and stop behavior before field testing.
