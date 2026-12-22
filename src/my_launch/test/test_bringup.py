"""Verify launch composition without starting any processes."""

from types import SimpleNamespace

from launch import LaunchContext
from launch.actions import ExecuteProcess, LogInfo, RegisterEventHandler
from my_launch.bringup import start_boards
import pytest


def context(reset='true'):
    ctx = LaunchContext()
    ctx.launch_configurations.update(port_1='/dev/first', port_2='/dev/second', reset=reset)
    return ctx


def test_reset_order_and_failure():
    ctx = context()
    handler, pulse = start_boards(ctx, 1)
    assert isinstance(handler, RegisterEventHandler)
    assert isinstance(pulse, ExecuteProcess)
    event = SimpleNamespace(returncode=1)
    callback = handler.event_handler.handle
    assert isinstance(callback(event, ctx)[0], LogInfo)
    event.returncode = 0
    assert isinstance(callback(event, ctx)[0], ExecuteProcess)


def test_skip_reset():
    actions = start_boards(context('false'), 2)
    assert len(actions) == 2
    assert all(isinstance(action, ExecuteProcess) for action in actions)


def test_repeated_device():
    ctx = context()
    ctx.launch_configurations['port_2'] = '/dev/first'
    with pytest.raises(ValueError):
        start_boards(ctx, 2)
