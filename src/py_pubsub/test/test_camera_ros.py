"""Test ROS camera publication without a physical camera."""

from unittest.mock import Mock, patch

import numpy as np
from py_pubsub.camfeed import MultiCameraPublisher
import rclpy


def test_frames_and_release():
    camera = Mock()
    camera.read.return_value = (True, np.zeros((5, 5, 3), dtype=np.uint8))
    rclpy.init(args=['--ros-args', '-p', 'camera_indices:=[2]'])
    try:
        with patch('cv2.VideoCapture', return_value=camera) as capture:
            node = MultiCameraPublisher()
            capture.assert_called_once_with(2)
        try:
            pub = node.streams[0][1]
            with patch.object(pub, 'publish') as publish:
                node.publish_frames()
                frame = publish.call_args.args[0]
                assert frame.format == 'jpeg'
                assert frame.header.stamp.sec > 0
                assert bytes(frame.data).startswith(b'\xff\xd8')
        finally:
            node.destroy_node()
        camera.release.assert_called_once()
    finally:
        rclpy.try_shutdown()
