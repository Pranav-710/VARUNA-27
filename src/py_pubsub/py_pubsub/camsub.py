"""Display the three compressed camera topics on a computer with a GUI."""

import cv2
import numpy as np
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage


def show(msg, name):
    if len(msg.data) == 0:
        return
    frame = cv2.imdecode(np.frombuffer(msg.data, np.uint8), cv2.IMREAD_COLOR)
    if frame is not None:
        cv2.imshow(name, frame)
        cv2.waitKey(1)


def main(args=None):
    rclpy.init(args=args)
    try:
        node = rclpy.create_node('camera_viewer')
        try:
            for i in range(1, 4):
                node.create_subscription(
                    CompressedImage, f'camera{i}/image_compressed',
                    lambda msg, name=f'Camera {i}': show(msg, name), qos_profile_sensor_data)
            rclpy.spin(node)
        finally:
            node.destroy_node()
            cv2.destroyAllWindows()
    finally:
        rclpy.try_shutdown()
