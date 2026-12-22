"""Start the ABEX camera profile."""

from py_pubsub.camera_server import serve


def main():
    serve('abex')


if __name__ == '__main__':
    main()
