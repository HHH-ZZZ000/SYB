#!/usr/bin/env python3
"""Package the final Memory Pendant submission ZIP inside D:\\SYB\\1\\cww.

Structure required by exam/assignment/04-提交与视频指南.md:

    <学号_姓名>/
    ├── memory_pendant/   (complete project, including .git/)
    ├── report.md
    └── video.mp4

Build outputs, virtualenvs, caches and managed_components are excluded to keep
the archive small; the repository history, sources, model file, partition
tables, tests, tools and docs are kept.
"""

import argparse
from pathlib import Path
import shutil
import sys
import zipfile

ROOT = Path(r"D:\SYB\1\cww").resolve()
PROJECT = ROOT / "memory_pendant"
DELIVERABLE = ROOT / "deliverable"

EXCLUDED_DIR_NAMES = {
    "build",
    "managed_components",
    ".cache",
    ".tmp",
    ".tools",
    ".venv",
    "__pycache__",
    ".pytest_cache",
}
EXCLUDED_FILE_NAMES = {
    ".DS_Store",
    "sdkconfig",
    "sdkconfig.old",
    "sdkconfig.embed",
    "sdkconfig.sdcard",
    "sdkconfig.sdcard_pure",
}
EXCLUDED_SUFFIXES = (".pyc", ".pyo")


def is_excluded(path: Path) -> bool:
    if any(part in EXCLUDED_DIR_NAMES or part.startswith("build_") for part in path.parts):
        return True
    if path.name in EXCLUDED_FILE_NAMES:
        return True
    return path.suffix in EXCLUDED_SUFFIXES


def checked(path: Path, must_exist: bool = True) -> Path:
    resolved = path.resolve()
    if resolved != ROOT and ROOT not in resolved.parents:
        raise ValueError(f"path escapes {ROOT}: {resolved}")
    if must_exist and not resolved.exists():
        raise FileNotFoundError(resolved)
    return resolved


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--student-id", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--video", type=Path, default=DELIVERABLE / "video.mp4")
    parser.add_argument("--report", type=Path, default=DELIVERABLE / "report.md")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    if not (PROJECT / ".git").is_dir():
        raise SystemExit("project .git directory missing")
    video = checked(args.video)
    if video.stat().st_size < 100_000:
        raise SystemExit(f"video looks too small: {video}")
    report = checked(args.report)
    report_text = report.read_text(encoding="utf-8")
    for marker in ("★", "（提交前填写）"):
        if marker in report_text:
            raise SystemExit(f"report still contains placeholder: {marker}")

    stem = f"{args.student_id}_{args.name}"
    output = args.output or (DELIVERABLE / f"{stem}.zip")
    output = checked(output, must_exist=False)
    output.parent.mkdir(parents=True, exist_ok=True)

    staging = DELIVERABLE / f"staging_{stem}"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    # Copy project without build/cache directories.
    dest_project = staging / "memory_pendant"
    for src in PROJECT.rglob("*"):
        rel = src.relative_to(PROJECT)
        if is_excluded(rel):
            continue
        dest = dest_project / rel
        if src.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)

    shutil.copy2(report, staging / "report.md")
    shutil.copy2(video, staging / "video.mp4")

    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for src in sorted(staging.rglob("*")):
            if src.is_file():
                arcname = Path(stem) / src.relative_to(staging)
                archive.write(src, arcname.as_posix())

    with zipfile.ZipFile(output) as archive:
        names = archive.namelist()
        if not any(n.endswith("memory_pendant/.git/HEAD") for n in names):
            raise SystemExit("ZIP verification failed: .git/HEAD missing")
        if f"{stem}/report.md" not in names or f"{stem}/video.mp4" not in names:
            raise SystemExit("ZIP verification failed: report.md or video.mp4 missing")
    print(f"ZIP_OK {output} bytes={output.stat().st_size} entries={len(names)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
