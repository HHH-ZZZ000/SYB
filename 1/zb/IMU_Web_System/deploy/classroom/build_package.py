"""Build a deployable zip from a clean Linux CPython 3.12 pip --target directory."""
import argparse
import importlib.metadata
import json
import os
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SERVER = ("app", "assistant", "camera", "classroom", "database", "delivery", "images",
          "observations", "records", "tasks", "telemetry", "vision", "vision_model")


def build(vendor, archive):
    if sys.platform != "linux" or sys.version_info[:2] != (3, 12) or os.uname().machine != "x86_64":
        raise SystemExit("Build from Linux x86_64 with CPython 3.12.")
    pins = dict(line.lower().split("==") for line in (HERE / "requirements.lock").read_text().splitlines())
    installed = {dist.metadata["Name"].lower(): dist.version
                 for dist in importlib.metadata.distributions(path=[vendor])}
    if installed != pins:
        raise SystemExit("Install the exact requirements.lock into a clean vendor directory.")
    if not list((vendor / "PIL").glob("_imaging.cpython-312-x86_64-linux-gnu.so")):
        raise SystemExit("Pillow must be built for Linux x86_64 CPython 3.12.")
    app_files = ["server/__init__.py"] + [f"server/{name}.py" for name in SERVER]
    app_files += ["server/week10_replay.json", "server/week11_replay.json"]
    app_files += ["web/index.html", "web/style.css", "web/platform.css", "web/assistant.css",
                  "web/vendor/echarts.min.js", "web/vendor/ECHARTS-LICENSE.txt", "web/vendor/ECHARTS-NOTICE.txt"]
    web = ROOT / "web"
    app_files += [str(path.relative_to(ROOT)) for path in web.glob("*.js")]
    for name in ("components", "lib", "models", "pages", "services"):
        app_files += [str(path.relative_to(ROOT)) for path in (web / name).glob("*.js")]
    local = {name: HERE / name for name in ("launch.py", "deploy.json", "requirements.lock")}
    local.update({name: ROOT / name for name in app_files})
    vendor_root = vendor.resolve()
    for path in vendor_root.rglob("*"):
        relative = path.relative_to(vendor_root)
        if (not path.is_file() or path.is_symlink() or "__pycache__" in relative.parts
                or relative.parts[0] == "bin" or path.name == "direct_url.json"):
            continue
        local[f"vendor/{relative.as_posix()}"] = path
    archive.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, source in sorted(local.items()):
            bundle.write(source, name)
    print(json.dumps({"files": len(local), "zip_bytes": archive.stat().st_size,
                      "unpacked_bytes": sum(path.stat().st_size for path in local.values())}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vendor", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    build(args.vendor, args.archive)
