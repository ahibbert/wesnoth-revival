"""Audit every arm64 MH_OBJECT member in target static archives against iOS 17.0."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import mmap
import re
import struct
import sys

FLOOR = (17, 0, 0)
AR_MAGIC = b"!<arch>\n"
ARM64 = 0x0100000C
MH_OBJECT = 1
LC_VERSION_MIN_IPHONEOS = 0x25
LC_BUILD_VERSION = 0x32

class AuditError(Exception):
    pass

def fail(message):
    raise AuditError(message)

def version(value):
    return value >> 16, (value >> 8) & 255, value & 255

def version_text(value):
    return ".".join(map(str, value))

def decode_member(data, start, end, archive, member):
    size = end - start
    if size < 32:
        fail(f"{archive}: member {member!r}: truncated Mach-O header ({size} bytes)")
    if data[start:start + 4] != b"\xcf\xfa\xed\xfe":
        fail(f"{archive}: member {member!r}: not a little-endian 64-bit Mach-O object")
    cpu, _subtype, filetype, ncmds, sizeofcmds = struct.unpack_from("<5I", data, start + 4)
    if cpu != ARM64:
        fail(f"{archive}: member {member!r}: unexpected CPU type 0x{cpu:x}, expected arm64")
    if filetype != MH_OBJECT:
        fail(f"{archive}: member {member!r}: Mach-O filetype {filetype}, expected MH_OBJECT (1)")
    commands_start = start + 32
    commands_end = commands_start + sizeofcmds
    if commands_end > end:
        fail(f"{archive}: member {member!r}: load commands exceed archive member bounds")
    pos = commands_start
    platform = None
    found_minimum = None
    for index in range(ncmds):
        if pos + 8 > commands_end:
            fail(f"{archive}: member {member!r}: load command {index} header exceeds command bounds")
        command, command_size = struct.unpack_from("<II", data, pos)
        if command_size < 8 or pos + command_size > commands_end:
            fail(f"{archive}: member {member!r}: invalid load command {index} size {command_size}")
        if command == LC_BUILD_VERSION:
            if command_size < 24:
                fail(f"{archive}: member {member!r}: truncated LC_BUILD_VERSION")
            platform_id, minimum = struct.unpack_from("<II", data, pos + 8)
            platform = {2: "iOS"}.get(platform_id, f"platform-{platform_id}")
            found_minimum = version(minimum)
        elif command == LC_VERSION_MIN_IPHONEOS:
            if command_size < 16:
                fail(f"{archive}: member {member!r}: truncated LC_VERSION_MIN_IPHONEOS")
            found_minimum = version(struct.unpack_from("<I", data, pos + 8)[0])
            platform = "iOS"
        pos += command_size
    if pos != commands_end:
        fail(f"{archive}: member {member!r}: sizeofcmds does not match ncmds traversal")
    if found_minimum is None:
        fail(f"{archive}: member {member!r}: missing iOS minimum-version load command")
    if platform != "iOS":
        fail(f"{archive}: member {member!r}: wrong platform {platform} {version_text(found_minimum)}")
    return f"{platform} {version_text(found_minimum)}"

def check_archive(path):
    counts = Counter()
    try:
        with path.open("rb") as stream:
            if path.stat().st_size == 0:
                fail(f"{path}: empty archive file")
            with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
                if data[:8] != AR_MAGIC:
                    fail(f"{path}: invalid ar archive magic")
                offset = 8
                objects = 0
                while offset < len(data):
                    if len(data) - offset < 60:
                        fail(f"{path}: truncated ar header at offset {offset}")
                    header = data[offset:offset + 60]
                    if header[58:60] != b"`\n":
                        fail(f"{path}: invalid ar header trailer at offset {offset}")
                    raw_name = header[:16].strip()
                    try:
                        member_size = int(header[48:58].decode("ascii").strip())
                    except (UnicodeDecodeError, ValueError):
                        fail(f"{path}: invalid ar member size at offset {offset}")
                    start = offset + 60
                    end = start + member_size
                    if end > len(data):
                        fail(f"{path}: ar member at offset {offset} exceeds archive bounds")
                    if raw_name.startswith(b"#1/"):
                        try:
                            name_size = int(raw_name[3:])
                        except ValueError:
                            fail(f"{path}: invalid extended ar member name at offset {offset}")
                        if name_size < 0 or name_size > member_size:
                            fail(f"{path}: extended ar name exceeds member bounds at offset {offset}")
                        name = data[start:start + name_size].rstrip(b"\0").decode("utf8", "replace")
                        member_start = start + name_size
                    else:
                        name = raw_name.decode("ascii", "replace").rstrip("/")
                        member_start = start
                    special = name.startswith("__.SYMDEF") or name in {"/", "//", "/SYM64/"}
                    if not special:
                        counts[decode_member(data, member_start, end, path.name, name)] += 1
                        objects += 1
                    next_offset = end + (member_size & 1)
                    if next_offset > len(data):
                        fail(f"{path}: missing ar padding byte at offset {end}")
                    offset = next_offset
                if objects == 0:
                    fail(f"{path}: archive contains no object members")
                return {"sha256": hashlib.sha256(data).hexdigest(), "objects": dict(counts)}
    except OSError as error:
        fail(f"{path}: cannot read archive: {error}")

def main():
    if len(sys.argv) != 4:
        fail("usage: check_ios_floor.py LIBDIR BUILD_LOG OUTPUT_JSON")
    libdir, log_path, output = map(Path, sys.argv[1:])
    if not libdir.is_dir():
        fail(f"library directory does not exist: {libdir}")
    if output.exists():
        fail(f"refusing to overwrite existing evidence: {output}")
    archives_found = sorted(libdir.glob("*.a"))
    if not archives_found:
        fail(f"no static archives found in {libdir}")
    archives = {path.name: check_archive(path) for path in archives_found}
    all_counts = Counter()
    for report in archives.values():
        all_counts.update(report["objects"])
    if not all_counts:
        fail(f"no object members found in archives under {libdir}")
    wrong = {name: report["objects"] for name, report in archives.items()
             if any(platform != f"iOS {version_text(FLOOR)}" for platform in report["objects"])}
    if wrong:
        fail(f"archives contain wrong platforms or versions: {wrong}")
    try:
        build_log = log_path.read_text(errors="replace")
    except OSError as error:
        fail(f"cannot read build log {log_path}: {error}")
    warnings = re.findall(r"/([^/\n]+\.a)\[[0-9]+\].*?was built for newer 'iOS' version \(([^)]+)\) than being linked \(([^)]+)\)", build_log)
    warning_counts = Counter(row[0] for row in warnings)
    report = {"archives": archives, "all_objects": dict(all_counts), "above_floor": {},
              "warning_count": len(warnings), "warnings_by_library": dict(warning_counts),
              "warning_versions": dict(Counter(f"{new} vs {linked}" for _, new, linked in warnings))}
    if warnings:
        fail(f"build log contains {len(warnings)} newer-iOS-version warnings: {dict(warning_counts)}")
    try:
        with output.open("x", encoding="utf8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    except FileExistsError:
        fail(f"refusing to overwrite existing evidence: {output}")
    print("Release libraries", len(archives), "member distribution", dict(all_counts))
    print("Newer-object warnings", len(warnings), "affected libraries", len(warning_counts), "largest contributors", warning_counts.most_common(5))

if __name__ == "__main__":
    try:
        main()
    except AuditError as error:
        print(f"floor audit error: {error}", file=sys.stderr)
        sys.exit(1)
