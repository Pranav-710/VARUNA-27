"""Start the AUTO camera profile."""

from py_pubsub.camera_server import serve


def main():
    serve('auto')


if __name__ == '__main__':
    main()
