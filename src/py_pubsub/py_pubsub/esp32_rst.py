"""Reset a single ESP32 over its USB serial bridge."""

import argparse
import time

import serial


def reset(port, baudrate):
    """Pulse RTS with DTR deasserted, then release both lines."""
    with serial.Serial(port, baudrate, exclusive=True) as ser:
        ser.dtr = False
        ser.rts = True
        try:
            time.sleep(0.1)
        finally:
            ser.rts = False


def main(argv=None, *, board=1):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default=f'/dev/esp32_{board}')
    parser.add_argument('--baud', default=115200, type=int)
    parser.add_argument('--dry-run', action='store_true', help='Print port without opening it')
    args = parser.parse_args(argv)
    if args.baud <= 0:
        parser.error('baud must be positive')
    if args.dry_run:
        print(f'Would reset {args.port} at {args.baud}')
        return 0
    try:
        reset(args.port, args.baud)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'ESP32 reset failed on {args.port}: {exc}\n')
    print(f'Reset pulse sent to {args.port}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
