"""Exercise installed templates and streams with synthetic images."""

from unittest.mock import Mock

import numpy as np
from py_pubsub.app import app
from py_pubsub.camera_server import create_app, devices, fix_data
import pytest
from sensor_msgs.msg import NavSatFix
from werkzeug.test import Client


@pytest.mark.parametrize('profile', ['abex', 'auto', 'recon', 'idmo', 'final'])
def test_stream(profile):
    name = next(iter(devices(profile)))
    camera = Mock()
    camera.read.side_effect = [(True, np.zeros((60, 80, 3), dtype=np.uint8)), (False, None)]
    state = {'overlay': False, 'yaw': 90, 'gps': fix_data(NavSatFix(latitude=float('nan')))}
    client = Client(create_app(profile, {name: camera}, state))
    page = client.get('/')
    assert page.status_code == 200
    assert f'/video/{name}' in page.get_data(as_text=True)
    assert client.get('/video/missing').status_code == 404
    assert client.get('/gps_data').json['latitude'] is None
    if profile == 'abex':
        assert client.post('/toggle_overlay', json={'enabled': True}).json['enabled']
    assert b'\xff\xd8' in client.get('/video/' + name).data


def test_auto_reserves_detector_camera():
    assert 'logitech' not in devices('auto')
    assert 'logitech' in devices('recon')


def test_science_dashboard():
    client = Client(app)
    assert client.get('/').status_code == 200
    assert client.get('/api/status').json['connected'] is False


def test_green_marker():
    from py_pubsub.color_detect import markers
    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    assert not markers(frame)
    frame[10:40, 15:45, 1] = 255
    assert len(markers(frame)) == 1
