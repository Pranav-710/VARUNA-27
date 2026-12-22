"""Start the IDMO camera profile."""

from py_pubsub.camera_server import serve


def main():
    serve('idmo')


if __name__ == '__main__':
    main()
