"""Build a self-contained Windows folder for RelicEscape with PyInstaller."""

import argparse
from importlib.metadata import distribution
from pathlib import Path
from shutil import copyfile
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
APP_NAME = "RelicEscape"
SOURCE_ONLY = {".md", ".txt", ".py", ".pyc", ".js", ".mjs"}
NOTICE_PREFIXES = ("license", "copying", "notice", "authors")


def runtime_files():
    """Keep game assets and configuration in their original relative locations."""
    for directory in ("assets", "data"):
        for source in sorted((ROOT / directory).rglob("*")):
            if not source.is_file():
                continue
            relative = source.relative_to(ROOT)
            if relative == Path("data/sections/workspace.json"):
                continue
            is_notice = source.name.lower().startswith(NOTICE_PREFIXES)
            if source.suffix.lower() in SOURCE_ONLY and not is_notice:
                continue
            yield source, relative.parent


def write_notices(bundle):
    notices = bundle / "Third-Party-Licenses"
    notices.mkdir(exist_ok=True)
    interpreter_license = Path(sys.base_prefix) / "LICENSE.txt"
    if interpreter_license.is_file():
        copyfile(interpreter_license, notices / "Python-LICENSE.txt")

    for name in ("PyInstaller", "pico2d", "PySDL2", "PySDL2-DLL", "Pillow"):
        package = distribution(name)
        for entry in package.files or ():
            if not entry.parts[0].endswith(".dist-info") or len(entry.parts) < 2:
                continue
            relative = Path(*entry.parts[1:])
            if relative.parts[0] != "licenses" and not relative.name.lower().startswith(NOTICE_PREFIXES):
                continue
            source = package.locate_file(entry)
            if source.is_file():
                target = notices / name / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                copyfile(source, target)


def build(output):
    from PyInstaller.__main__ import run

    output.mkdir(parents=True, exist_ok=True)
    bundle = output / APP_NAME
    if bundle.exists():
        raise FileExistsError(f"기존 배포 폴더가 있습니다. 새 출력 경로를 지정하세요. {bundle}")
    scratch_root = ROOT / ".cache"
    scratch_root.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="windows-package-", dir=scratch_root) as scratch:
        scratch = Path(scratch)
        arguments = [
            "--onedir", "--windowed", "--noupx",
            "--name", APP_NAME, "--distpath", str(output),
            "--workpath", str(scratch / "work"), "--specpath", str(scratch),
            "--collect-binaries", "sdl2dll", "--exclude-module", "pip",
            str(ROOT / "main.py"),
        ]
        for source, destination in runtime_files():
            arguments.extend(("--add-data", f"{source}:{destination.as_posix()}"))
        run(arguments)

    copyfile(ROOT / "docs/windows-player-readme.txt", bundle / "README.txt")
    write_notices(bundle)
    return bundle / f"{APP_NAME}.exe"


def main():
    parser = argparse.ArgumentParser(description="RelicEscape Windows 폴더형 배포본을 생성합니다.")
    parser.add_argument("--output", type=Path, default=ROOT / "dist", help="배포 폴더의 상위 경로")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("Windows에서 실행하세요.")
    print(build(args.output.resolve()))


if __name__ == "__main__":
    main()
