from launch import LaunchDescription
from launch.actions import ExecuteProcess

from my_launch.bringup import command


def generate_launch_description():
    return LaunchDescription([
        command('py_pubsub', 'camfeed_auto'),
        ExecuteProcess(cmd=['ros2', 'launch', 'openvino_cone_detection',
                            'openvino_cone_detection.launch.py'], output='screen'),
    ])
