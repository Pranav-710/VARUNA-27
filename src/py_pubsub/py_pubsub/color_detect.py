"""Highlight green field markers in a local camera window."""

import argparse

import cv2
import numpy as np


def markers(frame):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (25, 52, 72), (102, 255, 255))
    mask = cv2.dilate(mask, np.ones((5, 5), dtype=np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return [cv2.boundingRect(c) for c in contours if cv2.contourArea(c) > 300]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--camera', type=int, default=0)
    args = parser.parse_args()
    cam = cv2.VideoCapture(args.camera)
    try:
        while True:
            ok, frame = cam.read()
            if not ok:
                raise SystemExit(f'Cannot read camera {args.camera}')
            for x, y, width, height in markers(frame):
                cv2.rectangle(frame, (x, y), (x + width, y + height), (0, 255, 0), 2)
            cv2.imshow('Green markers', frame)
            if cv2.waitKey(10) & 0xff == ord('q'):
                return
    finally:
        cam.release()
        cv2.destroyAllWindows()
