"""Compile the Apple display-scale source against supported SDK targets."""
from pathlib import Path
import shlex
import subprocess
import sys


SOURCE = Path(__file__).resolve().parents[2] / "src/desktop/apple_video.mm"
TARGETS = (
    ("iphoneos", "arm64-apple-ios17.0"),
    ("iphonesimulator", "arm64-apple-ios17.0-simulator"),
    ("macosx", "arm64-apple-macos14.0"),
)


def main():
    failures = []
    for sdk, target in TARGETS:
        sdk_result = subprocess.run(
            ["xcrun", "--sdk", sdk, "--show-sdk-path"],
            check=True, capture_output=True, text=True,
        )
        sdk_path = sdk_result.stdout.strip()
        command = [
            "xcrun", "--sdk", sdk, "clang++",
            "-target", target,
            "-isysroot", sdk_path,
            "-std=c++17",
            "-Werror=objc-multiple-method-names",
            "-fsyntax-only", str(SOURCE),
        ]
        print(f"SDK {sdk}: {sdk_path}")
        print("COMMAND " + shlex.join(command))
        result = subprocess.run(command, capture_output=True, text=True)
        if result.stdout:
            print(result.stdout, end="")
        if result.stderr:
            print(result.stderr, end="", file=sys.stderr)
        print(f"EXIT {sdk} {result.returncode}")
        if result.returncode:
            failures.append(sdk)
    if failures:
        print("FAIL " + ", ".join(failures), file=sys.stderr)
        return 1
    print("PASS all Apple display-scale SDK targets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
