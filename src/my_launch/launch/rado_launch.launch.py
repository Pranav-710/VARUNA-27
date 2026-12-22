from my_launch.bringup import profile


def generate_launch_description():
    return profile(3, camera='camfinal', gps=True, lidar=True)
