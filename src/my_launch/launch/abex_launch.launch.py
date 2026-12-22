from my_launch.bringup import profile


def generate_launch_description():
    return profile(5, camera='camfeed_abex', gps=True, dashboard=True)
