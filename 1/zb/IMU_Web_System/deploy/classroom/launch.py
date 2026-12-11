"""Start the bundled Linux service without pip, external access or writable code."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    if sys.version_info[:2] != (3, 12) or sys.platform != "linux" or os.uname().machine != "x86_64":
        raise SystemExit("This artifact requires CPython 3.12 on Linux x86_64.")
    os.chdir(ROOT)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT / "vendor"))
    from gunicorn.app.wsgiapp import run

    sys.argv = [sys.argv[0], "--bind", "0.0.0.0:8000", "--workers", "1",
                "--worker-class", "gthread", "--threads", "4", "--backlog", "32",
                "--worker-tmp-dir", os.environ.get("IMU_DATA_DIR", "/data"),
                "--no-control-socket", "--timeout", "30", "server.classroom:create_classroom()"]
    run()


if __name__ == "__main__":
    main()
