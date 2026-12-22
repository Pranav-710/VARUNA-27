from my_launch.bringup import profile


def generate_launch_description():
    return profile(5, gps=True, lidar=True)
