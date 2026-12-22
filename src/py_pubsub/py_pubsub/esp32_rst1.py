"""Compatibility command for board 2."""

from py_pubsub.esp32_rst import main as reset_main


def main(argv=None):
    return reset_main(argv, board=2)


if __name__ == '__main__':
    raise SystemExit(main())
