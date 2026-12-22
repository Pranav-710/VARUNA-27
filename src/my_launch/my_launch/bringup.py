"""Compose the legacy mission and smaller NUC profiles from common actions."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, LogInfo, OpaqueFunction
from launch.actions import RegisterEventHandler
from launch.conditions import IfCondition
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def command(package, executable, *arguments, **options):
    return ExecuteProcess(cmd=['ros2', 'run', package, executable, *arguments],
                          output='screen', **options)


def board_actions(number, port, reset):
    agent = command('micro_ros_agent', 'micro_ros_agent', 'serial', '--dev', port,
                    name=f'agent_{number}')
    if not reset:
        return [agent]
    pulse = command('py_pubsub', 'esp32rst', '--port', port, name=f'reset_{number}')

    def after_reset(event, context):
        if context.is_shutdown:
            return []
        if event.returncode:
            return [LogInfo(msg=f'ERROR: Reset failed on {port}. Agent {number} skipped.')]
        return [agent]

    handler = OnProcessExit(target_action=pulse, on_exit=after_reset)
    return [RegisterEventHandler(handler), pulse]


def start_boards(context, count):
    ports = [LaunchConfiguration(f'port_{i}').perform(context) for i in range(1, count + 1)]
    if len(set(ports)) != len(ports) or not all(ports):
        raise ValueError('Give every ESP32 a distinct, nonempty serial port')
    reset = IfCondition(LaunchConfiguration('reset')).evaluate(context)
    actions = []
    for number, port in enumerate(ports, 1):
        actions.extend(board_actions(number, port, reset))
    return actions


def profile(boards, *, camera=None, gps=False, lidar=False, dashboard=False, controller=None):
    actions = [DeclareLaunchArgument('reset', default_value='true',
                                     description='Pulse RTS before each serial agent starts')]
    for i in range(1, boards + 1):
        actions.append(DeclareLaunchArgument(f'port_{i}', default_value=f'/dev/esp32_{i}'))
    actions.append(OpaqueFunction(function=start_boards, args=[boards]))
    if camera:
        actions.append(DeclareLaunchArgument('camera', default_value='true'))
        actions.append(command('py_pubsub', camera,
                               condition=IfCondition(LaunchConfiguration('camera'))))
    if dashboard:
        actions.append(command('py_pubsub', 'dashboard'))
    if gps:
        actions.extend([
            DeclareLaunchArgument('gps', default_value='true'),
            DeclareLaunchArgument('gps_port', default_value='/dev/gps'),
            DeclareLaunchArgument('gps_baud', default_value='9600'),
            Node(package='nmea_navsat_driver', executable='nmea_serial_driver',
                 parameters=[{'port': LaunchConfiguration('gps_port'),
                              'baud': LaunchConfiguration('gps_baud')}],
                 condition=IfCondition(LaunchConfiguration('gps')), output='screen'),
        ])
    if lidar:
        actions.extend([
            DeclareLaunchArgument('lidar', default_value='true'),
            ExecuteProcess(cmd=['ros2', 'launch', 'ldlidar_stl_ros2', 'ld19.launch.py'],
                           output='screen', condition=IfCondition(LaunchConfiguration('lidar'))),
        ])
    if controller:
        actions.extend([
            DeclareLaunchArgument('teleop', default_value='false',
                                  description=f'Enable {controller} command output'),
            Node(package='cpp_pubsub', executable=controller, output='screen',
                 condition=IfCondition(LaunchConfiguration('teleop'))),
        ])
    return LaunchDescription(actions)
