from launch import LaunchDescription

from my_launch.bringup import command


def generate_launch_description():
    return LaunchDescription([command('py_pubsub', 'camfeed_recon')])
