from my_launch.bringup import profile


def generate_launch_description():
    return profile(2, camera='camfinal', controller='nuc_2ps4')
