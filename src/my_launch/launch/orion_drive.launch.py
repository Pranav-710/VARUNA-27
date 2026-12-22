from my_launch.bringup import profile


def generate_launch_description():
    return profile(1, camera='camfinal', controller='ps4')
