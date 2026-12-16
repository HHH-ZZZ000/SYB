"""Open a temporary classroom session on the USB console. Never save the password."""
import argparse
import base64
import getpass
import sys
import time
import warnings

import serial

READY = b"IMU: BASIC_READY http://123.58.43.162/groups/huchuning"


def open_board(port):
    board = serial.Serial(None, 115200, timeout=0.2, write_timeout=2)
    board.dtr = board.rts = False
    board.port = port
    board.open()
    board.reset_input_buffer()
    return board


def login(board, get_password):
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        line = board.readline().strip().split(b"\x1b[0m")[0]
        if line.endswith(READY):
            value = base64.b64encode(b"huchuning:" + get_password().encode("utf-8"))
            if len(value) > 160:
                raise ValueError("Password exceeds board input limit")
            board.write(b"basic " + value + b"\n")
            return
    raise TimeoutError("No matching classroom prompt. Check the port and firmware.")


def logout(board):
    # The firmware only allows a software restart once the delivery queue drains.
    for _ in range(20):
        board.write(b"logout\n")
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            line = board.readline()
            if b"IMU: SESSION_END" in line or READY in line:
                return True
    return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="COM3")
    parser.add_argument("--logout", action="store_true")
    args = parser.parse_args()
    with open_board(args.port) as board:
        if not args.logout:
            if not sys.stdin.isatty():
                sys.exit("Use a terminal with hidden password input.")
            warnings.simplefilter("error", getpass.GetPassWarning)
            print("Teaching HTTP Basic is unencrypted. Use non-private test data only.")
            login(board, lambda: getpass.getpass("Group password: "))
            print("Sent via USB. Ctrl+C to end. Closing the terminal alone does not log out.")
            try:
                while True:
                    line = board.readline()
                    if b"IMU: HTTP_OK status=201" in line:
                        print("Sample acknowledged", line.split(b"status=201 ")[1].split()[0].decode("ascii"))
                    elif b"IMU: CLOCK_SYNC_FAILED" in line or b"IMU: HTTP_FAILED" in line:
                        print("Check the gateway, network and group login.")
                    elif READY in line:
                        sys.exit("Board restarted. Session closed.")
            except KeyboardInterrupt:
                pass
        if not logout(board):
            sys.exit("Logout not confirmed. Check Wi-Fi and the queue, then use --logout.")
        print("Session ended.")
