#!/usr/bin/env python3
"""Portable regression fixture for issue 18's iOS web/local opener split."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile


FORBIDDEN = ("fork(", "execlp(", "waitpid(")
WEB_CASES = (
    "https://forums.wesnoth.org/",
    "https://discord.gg/battleforwesnoth",
    "https://web.libera.chat/#wesnoth",
    "https://steamcommunity.com/app/599390/discussions/",
    "https://www.reddit.com/r/wesnoth/",
    "https://www.spi-inc.org/projects/wesnoth/",
)
LOCAL_CASES = (
    "/fixture/profile/saves/current",
    "/fixture/profile/cache",
    "/fixture/profile/screenshots/example.png",
)


def choose_compiler() -> list[str]:
    requested = os.environ.get("CXX")
    if requested:
        return shlex.split(requested, posix=os.name != "nt")
    windows_compiler = Path("C:/rtools44/x86_64-w64-mingw32.static.posix/bin/g++.exe")
    if windows_compiler.is_file():
        return [str(windows_compiler)]
    compiler = shutil.which("g++") or shutil.which("c++")
    if not compiler:
        raise RuntimeError("No C++ compiler found (set CXX or install g++/c++)")
    return [compiler]


def run(command: list[str], *, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, check=False)


def short(output: str) -> str:
    lines = output.splitlines()
    errors = [line for line in lines if "error:" in line.lower() or "fatal" in line.lower()]
    if errors:
        return "\n".join(errors[-8:])
    return "\n".join(lines[-24:])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tree", type=Path, default=Path("."), help="source tree containing src/desktop")
    args = parser.parse_args()
    tree = args.tree.resolve()
    source = tree / "src/desktop/open.cpp"
    include = tree / "src"
    if not source.is_file():
        print(f"FAIL: opener source not found: {source}")
        return 2

    try:
        compiler = choose_compiler()
    except RuntimeError as exc:
        print(f"FAIL: {exc}")
        return 2
    print("Compiler:", " ".join(compiler))
    print("Source:", source)

    with tempfile.TemporaryDirectory(prefix="wesnoth-opener-") as temp_name:
        temp = Path(temp_name)
        (temp / "TargetConditionals.h").write_text(
            "#ifndef TARGET_OS_IPHONE\n#define TARGET_OS_IPHONE 0\n#endif\n", encoding="utf-8")
        if os.name == "nt":
            (temp / "sys").mkdir()
            (temp / "sys/wait.h").write_text("/* preprocessing only */\n", encoding="utf-8")
        (temp / "log.hpp").write_text(
            "namespace lg { struct log_domain { explicit log_domain(const char*) {} }; "
            "struct sink { template<class T> sink& operator<<(const T&) { return *this; } }; }\n"
            "static lg::sink opener_log_sink;\n#define LOG_STREAM(level, domain) opener_log_sink\n", encoding="utf-8")
        (temp / "unicode.hpp").write_text(
            "#include <string>\ntemplate<class T> T unicode_cast(const std::string& value) { return T(value.begin(), value.end()); }\n",
            encoding="utf-8")
        (temp / "revival_ios.hpp").write_text(
            "#pragma once\n#include <string>\nnamespace revival_ios {\n"
            "bool open_web_url(const std::string&);\n"
            "bool open_local_object(const std::string&);\n}\n", encoding="utf-8")
        (temp / "serialization").mkdir()
        (temp / "serialization/unicode.hpp").write_text(
            "#include <string>\ntemplate<class T> T unicode_cast(const std::string& value) { return T(value.begin(), value.end()); }\n",
            encoding="utf-8")

        common = [*compiler, "-std=c++17", "-I", str(temp), "-I", str(include)]
        ios = run([*common, "-E", "-D__APPLE__", "-DTARGET_OS_IPHONE=1", str(source)])
        if ios.returncode:
            print("FAIL: iOS preprocessing failed")
            print(short(ios.stdout))
            return 1
        ios_body = ios.stdout.rsplit("namespace desktop", 1)[-1]
        present = [call for call in FORBIDDEN if call in ios_body]
        print("iOS preprocessed subprocess calls:", present or "none")

        mac = run([*common, "-E", "-D__APPLE__", "-DTARGET_OS_IPHONE=0", str(source)])
        if mac.returncode:
            print("FAIL: macOS preprocessing failed")
            print(short(mac.stdout))
            return 1
        mac_body = mac.stdout.rsplit("namespace desktop", 1)[-1]
        mac_ok = all(call in mac_body for call in FORBIDDEN) and '"open"' in mac_body
        print("macOS launch implementation retained:", "yes" if mac_ok else "no")

        if present:
            print("FAIL: iOS-selected opener still contains desktop subprocess calls; baseline code was not run")
            return 1
        if not mac_ok:
            print("FAIL: macOS open launcher implementation was not retained")
            return 1

        fixture = temp / "fixture.cpp"
        fixture.write_text(
            '#include <string>\n#include <vector>\n#include <iostream>\n'
            '#include "desktop/open.hpp"\n'
            'namespace revival_ios { std::vector<std::string> web_calls, local_calls; bool web_result=true, local_result=true; '
            'bool open_web_url(const std::string& s) { web_calls.push_back(s); return web_result; } '
            'bool open_local_object(const std::string& s) { local_calls.push_back(s); return local_result; } }\n'
            'int main() {\n'
            ' const std::vector<std::string> web={' + ','.join('"' + x + '"' for x in WEB_CASES) + '};\n'
            ' const std::vector<std::string> local={' + ','.join('"' + x + '"' for x in LOCAL_CASES) + '};\n'
            ' for(const auto& s:web) if(desktop::open_object(s)!=true) return 10;\n'
            ' for(const auto& s:local) if(desktop::open_local_object(s)!=true) return 11;\n'
            ' if(revival_ios::web_calls!=web || revival_ios::local_calls!=local) return 12;\n'
            ' revival_ios::web_calls.clear(); revival_ios::web_result=false;\n'
            ' if(desktop::open_object(web.front())!=false || revival_ios::web_calls.size()!=1) return 13;\n'
            ' revival_ios::local_calls.clear(); revival_ios::local_result=false;\n'
            ' if(desktop::open_local_object(local.front())!=false || revival_ios::local_calls.size()!=1) return 14;\n'
            ' std::cout << "PASS: exact web and local dispatch; both failure results preserved\\n";\n'
            '}\n', encoding="utf-8")
        executable = temp / ("fixture.exe" if os.name == "nt" else "fixture")
        built = run([*common, "-D__APPLE__", "-DTARGET_OS_IPHONE=1", str(source), str(fixture), "-o", str(executable)])
        if built.returncode:
            print("FAIL: iOS mock fixture did not compile")
            print(short(built.stdout))
            return 1
        tested = run([str(executable)])
        if tested.returncode:
            print(f"FAIL: iOS dispatch fixture exited {tested.returncode}")
            print(tested.stdout)
            return 1
        print(tested.stdout.rstrip())
        print("PASS: macOS branch retains open launcher and subprocess implementation")
    return 0


if __name__ == "__main__":
    sys.exit(main())
