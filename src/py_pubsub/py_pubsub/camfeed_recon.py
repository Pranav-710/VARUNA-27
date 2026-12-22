"""Start the RECON camera profile."""

from py_pubsub.camera_server import serve


def main():
    serve('recon')


if __name__ == '__main__':
    main()
