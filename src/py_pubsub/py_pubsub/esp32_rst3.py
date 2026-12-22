"""Compatibility command for board 4."""

from py_pubsub.esp32_rst import main as reset_main


def main(argv=None):
    return reset_main(argv, board=4)


if __name__ == '__main__':
    raise SystemExit(main())
