"""Exercise every reset alias without touching a device."""

import importlib
from unittest.mock import call, patch

import pytest


@pytest.mark.parametrize('index', range(5))
def test_alias(index, capsys):
    with patch('serial.Serial') as serial:
        module = importlib.import_module('py_pubsub.esp32_rst' + str(index or ''))
        assert module.main(['--dry-run']) == 0
        assert f'/dev/esp32_{index + 1} at 115200' in capsys.readouterr().out
        serial.assert_not_called()


def test_pulse():
    from py_pubsub.esp32_rst import main
    events = []

    class Bridge:
        def __setattr__(self, key, value):
            events.append((key, value))

    with patch('serial.Serial') as serial, patch('time.sleep') as sleep:
        serial.return_value.__enter__.return_value = Bridge()
        assert main(['--port', '/dev/test', '--baud', '57600']) == 0
        serial.assert_called_once_with('/dev/test', 57600, exclusive=True)
        assert events == [('dtr', False), ('rts', True), ('rts', False)]
        assert sleep.call_args_list == [call(0.1)]
        serial.return_value.__exit__.assert_called_once()


def test_failed_reset():
    from py_pubsub.esp32_rst import main
    with patch('serial.Serial', side_effect=OSError('busy')), pytest.raises(SystemExit) as error:
        main([])
    assert error.value.code == 1
