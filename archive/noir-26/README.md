# NOIR-26 navigation experiments

These are the 14 controller prototypes from the NUC workspace. They are kept here for comparison. The live controller is [rado_final](../../src/cpp_pubsub/src/rado_final.cpp). Neither colcon nor the active CMake project builds the experiments.

| Files | What to look for |
| --- | --- |
| rough01–02 | Early GPS and heading controllers |
| rough03–05 | UTM conversion and goal tracking |
| rough06–08 | Additional LiDAR obstacle handling |
| rough09 | Navigation and target approach |
| rough10–11 | LiDAR object following |
| rough12–14 | Later goal, search and approach state machines |

The old files named `rough.cpp` and `ROUGH.cpp` are now `rough01.cpp` and `rough02.cpp`. This avoids collisions on case-insensitive filesystems. Original topics, test coordinates and tuning values are historical. These files can publish drive commands and must stay isolated from live actuators.
