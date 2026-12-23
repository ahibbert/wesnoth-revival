"""Contract fixture for compile-device.sh's optional offline vcpkg route."""
import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

PIN = '10ceb139a610ebf3c6aa49cdc4a4b7f3db5d3f2b'
LUA = '1ab3208a1fceb12fca8f24ba57d6e13c5bff15e3'
parser = argparse.ArgumentParser()
parser.add_argument('--tree', type=Path, required=True, help='candidate tree containing ios/compile-device.sh')
parser.add_argument('--bash', default='C:/Program Files/Git/bin/bash.exe' if os.name == 'nt' else 'bash')
args = parser.parse_args()
source_script = args.tree.resolve() / 'ios/compile-device.sh'
if not source_script.is_file():
    sys.exit(f'FAIL: candidate recipe is absent: {source_script}')
script_bytes = source_script.read_bytes()
syntax = subprocess.run([args.bash, '-n', str(source_script)], text=True, capture_output=True)
if syntax.returncode:
    sys.exit(f'FAIL: shell syntax: {syntax.stdout}{syntax.stderr}')

with tempfile.TemporaryDirectory(prefix='offline recipe fixture ') as temp:
    base = Path(temp)
    src, work, vcpkg, tools = [base / n for n in ('checkout with spaces', 'owned work', 'vcpkg pin', 'fake tools')]
    for path in (src / 'ios', vcpkg / 'scripts/buildsystems', tools, base / 'unrelated cwd'):
        path.mkdir(parents=True)
    script = src / 'ios/compile-device.sh'
    script.write_bytes(script_bytes)
    inputs = ['CMakeLists.txt', '.gitmodules', 'ios/toolchain-ios.cmake',
              'ios/overlay-triplets/arm64-ios-revival.cmake', 'ios/overlay-ports/icu/portfile.cmake',
              'ios/overlay-ports/sdl2/portfile.cmake', 'ios/overlay-ports/sdl2/0005-uiscene-lifecycle.patch',
              'src/modules/lua/lua.h', 'ios/manifest/vcpkg.json']
    for name in inputs:
        path = src / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"builtin-baseline":"' + PIN + '"}' if name.endswith('.json') else 'fixture\n')
    (vcpkg / 'scripts/buildsystems/vcpkg.cmake').write_text('fixture\n')
    logger = '''#!/usr/bin/env bash
set -eu
name=${0##*/}
printf '%s\\0' "$name" "$@" >> "$CALL_LOG"
printf '\\n' >> "$CALL_LOG"
case "$name" in
git)
  if [[ "$*" == *'rev-parse --show-toplevel' ]]; then
    if [[ "${UNINITIALIZED:-0}" == 1 ]]; then printf '%s\\n' "$SOURCE_ROOT"; else printf '%s\\n' "$2"; fi
  elif [[ "$*" == *'rev-parse HEAD' ]]; then
    if [[ "$2" == *'vcpkg pin' ]]; then echo "${VCPKG_PIN}";
    elif [[ "$2" == *'/src/modules/lua' ]]; then echo "$FIXTURE_LUA_PIN"; else echo fixture-source-revision; fi
  elif [[ "$*" == *'ls-files --stage'* ]]; then printf '160000 %s 0\\tsrc/modules/lua\\n' "$FIXTURE_LUA_PIN"; fi ;;
cmake) if [[ "${1:-}" == --version ]]; then echo 'cmake version 3.31.6'; fi ;;
pkg-config) echo 0.29.2 ;;
xcrun) echo '/fixture/iPhoneOS SDK' ;;
vcpkg) exit "${FAKE_VCPKG_EXIT:-0}" ;;
esac
'''
    for name in ('git', 'cmake', 'ninja', 'pkg-config', 'm4', 'autoconf', 'automake', 'libtool', 'xcrun'):
        path = tools / name
        path.write_text(logger, newline='\n')
        path.chmod(0o755)
    (tools / 'python3').write_text('#!/bin/bash\nexec ' + shlex.quote(sys.executable.replace('\\', '/')) + ' "$@"\n', newline='\n')
    (tools / 'python3').chmod(0o755)
    shutil.copyfile(tools / 'cmake', vcpkg / 'vcpkg')
    (vcpkg / 'vcpkg').write_text(logger, newline='\n')
    (vcpkg / 'vcpkg').chmod(0o755)
    log = base / 'calls.log'
    env = dict(os.environ, CALL_LOG=str(log), VCPKG_PIN=PIN, FIXTURE_LUA_PIN=LUA, SOURCE_ROOT=str(src))

    def run(extra=(), overrides=None, succeeds=True, expected_code=0):
        log.write_bytes(b'')
        cmd = ['bash', str(script).replace('\\', '/'), '--vcpkg-root', str(vcpkg).replace('\\', '/'),
               '--work-root', str(work).replace('\\', '/'), '--jobs', '3', *extra]
        tool_path = str(tools).replace('\\', '/')
        if os.name == 'nt':
            tool_path = '/' + tool_path[0].lower() + tool_path[2:]
        command = 'export PATH=' + shlex.quote(tool_path + ':/usr/bin:/bin') + '; exec ' + shlex.join(cmd)
        result = subprocess.run([args.bash, '-c', command], cwd=base / 'unrelated cwd',
                                env=dict(env, **(overrides or {})), text=True, capture_output=True)
        assert (result.returncode == expected_code) == succeeds, (
            f'extra={extra}, overrides={overrides}, exit={result.returncode}\n{result.stdout}{result.stderr}')
        calls = [line.split(b'\0')[:-1] for line in log.read_bytes().splitlines()]
        mutations = [call for call in calls if call and (call[0] == b'vcpkg' or
                     (call[0] == b'cmake' and call[1] != b'--version'))]
        assert not work.exists(), 'fake route unexpectedly created output'
        return result, [[part.decode() for part in call] for call in mutations], calls

    baseline, default_mutations, default_calls = run()
    if baseline.returncode:
        sys.exit('FAIL: recipe rejected the existing default route: ' + baseline.stderr.strip())
    try:
        offline, offline_mutations, offline_calls = run(['--offline'])
    except AssertionError as error:
        sys.exit('FAIL: recipe rejected --offline or violated its fake-tool contract: ' + str(error))
    if offline.returncode:
        sys.exit('FAIL: recipe rejected --offline: ' + offline.stderr.strip())
    assert len(default_mutations) == len(offline_mutations) == 3, (default_mutations, offline_mutations)
    default_install, default_configure, default_build = default_mutations
    offline_install, offline_configure, offline_build = offline_mutations
    if offline_install != default_install + ['--no-downloads', '--binarysource=clear']:
        sys.exit('FAIL: offline vcpkg install must add only --no-downloads and --binarysource=clear; '
                 f'default={default_install!r}; offline={offline_install!r}')
    assert offline_configure == default_configure and offline_build == default_build, 'offline changed CMake route'
    assert not any(arg in ('--no-downloads', '--binarysource=clear') for arg in default_install), default_install
    assert all('overlay-triplets=' in arg or 'overlay-ports=' in arg for arg in offline_install if arg.startswith('--overlay-'))
    assert sum(call[0] == b'vcpkg' for call in default_calls) == 1
    assert sum(call[0] == b'vcpkg' for call in offline_calls) == 1
    # The fixture exposes only wrappers and the recipe's normal git reads; no external fetcher is available.
    assert not any(call[0] in (b'curl', b'wget') for call in default_calls + offline_calls)
    dry, dry_mutations, _ = run(['--offline', '--dry-run'])
    assert dry.returncode == 0 and not dry_mutations, dry.stderr
    assert '--no-downloads' in dry.stdout and '--binarysource=clear' in dry.stdout, dry.stdout
    failed, failed_mutations, failed_calls = run(['--offline'], {'FAKE_VCPKG_EXIT': '23'}, succeeds=True, expected_code=23)
    assert len(failed_mutations) == 1 and failed_mutations[0][0] == 'vcpkg', failed_mutations
    assert all(call[0] != b'cmake' or call[1] == b'--version' for call in failed_calls), 'CMake configure/build ran after vcpkg failure'
    print('PASS: default route unchanged; offline vcpkg adds exactly --no-downloads --binarysource=clear')
    print('PASS: overlay arguments, configure/build commands and spaced paths preserved')
    print('PASS: offline dry-run performs no operation; vcpkg failure propagates before CMake')
    print('LIMIT: fake tools only; no vcpkg, download, SDK or native build was run')
