from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('viewer', default_value='false',
                              description='Show OpenCV windows on the local display'),
        Node(package='py_pubsub', executable='campub', output='screen'),
        Node(package='py_pubsub', executable='camsub', output='screen',
             condition=IfCondition(LaunchConfiguration('viewer'))),
    ])
