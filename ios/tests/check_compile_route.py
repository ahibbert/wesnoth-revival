"""Offline wrapper contract; fake tools do not compile or install anything."""
import argparse
import hashlib
import json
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
parser.add_argument('--script', type=Path, default=Path(__file__).resolve().parents[1] / 'compile-device.sh')
parser.add_argument('--bash', default='C:/Program Files/Git/bin/bash.exe' if os.name == 'nt' else 'bash')
args = parser.parse_args()
if not args.script.is_file():
    sys.exit(f'FAIL: documented portable entry point is absent: {args.script}')
script_bytes = args.script.read_bytes()
assert subprocess.run([args.bash, '-n', str(args.script)]).returncode == 0
checks = []
with tempfile.TemporaryDirectory(prefix='compile route fixture ') as temp:
    base = Path(temp)
    src, work, vcpkg, tools = [base / name for name in ('checkout with spaces', 'owned work', 'vcpkg pin', 'fake tools')]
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
        path.write_text(json.dumps({'builtin-baseline': PIN}) if name.endswith('.json') else 'fixture\n')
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
  elif [[ "$*" == *'ls-files --stage'* ]]; then printf '160000 %s 0\\tsrc/modules/lua\\n' "$FIXTURE_LUA_PIN";
  elif [[ "$*" == *'status --porcelain'* && "${DIRTY_LUA:-0}" == 1 && "$2" == *'/src/modules/lua' ]]; then echo ' M lua.h'; fi ;;
cmake) if [[ "${1:-}" == --version ]]; then echo 'cmake version 3.31.6'; fi ;;
pkg-config) echo 0.29.2 ;;
xcrun) echo '/fixture/iPhoneOS SDK' ;;
esac
'''
    for name in ('git', 'cmake', 'ninja', 'pkg-config', 'm4', 'autoconf', 'automake', 'libtool', 'xcrun'):
        path = tools / name
        path.write_text(logger, newline='\n')
        path.chmod(0o755)
    (tools / 'python3').write_text('#!/bin/bash\nexec ' + shlex.quote(sys.executable.replace('\\', '/')) + ' "$@"\n', newline='\n')
    (tools / 'python3').chmod(0o755)
    shutil.copyfile(tools / 'cmake', vcpkg / 'vcpkg')
    (vcpkg / 'vcpkg').chmod(0o755)
    log = base / 'calls.log'
    env = dict(os.environ, CALL_LOG=str(log), VCPKG_PIN=PIN, FIXTURE_LUA_PIN=LUA, SOURCE_ROOT=str(src))
    def run(extra=(), overrides=None, succeeds=True, message=None, isolated_tools=False):
        log.write_bytes(b'')
        cmd = ['bash', str(script).replace('\\', '/'), '--vcpkg-root', str(vcpkg).replace('\\', '/'),
               '--work-root', str(work).replace('\\', '/'), '--jobs', '3', *extra]
        tool_path = str(tools).replace('\\', '/')
        if os.name == 'nt':
            tool_path = '/' + tool_path[0].lower() + tool_path[2:]
        if isolated_tools and os.name != 'nt':
            shell = shutil.which(args.bash)
            if not shell:
                raise RuntimeError(f'absolute Bash executable unavailable: {args.bash}')
            cmd[0] = shell
            child_path = tool_path
        else:
            shell = args.bash
            child_path = tool_path + ':/usr/bin:/bin'
        command = 'export PATH=' + shlex.quote(child_path) + '; exec ' + shlex.join(cmd)
        result = subprocess.run([shell, '-c', command], cwd=base / 'unrelated cwd',
                                env=dict(env, **(overrides or {})), text=True, capture_output=True)
        assert (result.returncode == 0) == succeeds, f'case={overrides}, extra={extra}\n' + result.stdout + result.stderr + '\nCALLS=' + repr(log.read_bytes())
        if message:
            assert message in result.stderr, result.stderr
        calls = [line.split(b'\0')[:-1] for line in log.read_bytes().splitlines()]
        mutations = [call for call in calls if call and (call[0] == b'vcpkg' or (call[0] == b'cmake' and call[1] != b'--version'))]
        if not succeeds or '--dry-run' in extra:
            assert not mutations, mutations
        assert not work.exists(), 'preflight/fake tools unexpectedly created output'
        return result, mutations
    result, _ = run(['--dry-run'])
    assert result.stdout.count('command:') == 3
    for expected in ('arm64-ios-revival', 'ios/manifest', 'ios/overlay-triplets', 'ios/overlay-ports',
                     'VCPKG_MANIFEST_MODE=OFF', 'toolchain-ios.cmake', 'ENABLE_NLS=OFF'):
        assert expected in result.stdout, expected
    checks.append('dry-run: spaced checkout/dependency/output roots, unrelated cwd; no install/configure/build or output mutation')
    _, mutations = run()
    assert len(mutations) == 3, mutations
    install, configure, build = [[part.decode() for part in call] for call in mutations]
    assert install[1:4] == ['install', '--triplet', 'arm64-ios-revival']
    assert any(part.endswith('/ios/manifest') and part.startswith('--x-manifest-root=') for part in install)
    for flag in ('-DENABLE_GAME=ON', '-DENABLE_SERVER=OFF', '-DENABLE_CAMPAIGN_SERVER=OFF',
                 '-DENABLE_MYSQL=OFF', '-DENABLE_TESTS=OFF', '-DENABLE_NLS=OFF',
                 '-DENABLE_SYSTEM_LUA=OFF', '-DCMAKE_BUILD_TYPE=Release', '-DVCPKG_MANIFEST_MODE=OFF'):
        assert flag in configure, flag
    assert build[-4:] == ['--target', 'wesnoth', '-j', '3']
    checks.append('execution: exactly three fake operations; preserved install/configure/build flags and argument boundaries')
    for overrides, message in [({'VCPKG_PIN': 'wrong'}, 'vcpkg revision'),
                               ({'FIXTURE_LUA_PIN': 'wrong'}, 'Lua gitlink'),
                               ({'UNINITIALIZED': '1'}, 'Lua submodule is uninitialized'),
                               ({'DIRTY_LUA': '1'}, 'Lua submodule must be clean')]:
        run(['--dry-run'], overrides, False, message)
    missing = src / 'ios/toolchain-ios.cmake'
    missing.unlink()
    run(['--dry-run'], succeeds=False, message='required source input missing')
    missing.write_text('fixture')
    (tools / 'xcrun').rename(tools / 'xcrun-disabled')
    run(['--dry-run'], succeeds=False, message='required tool unavailable: xcrun', isolated_tools=True)
    (tools / 'xcrun-disabled').rename(tools / 'xcrun')
    run(['--build-dir', str(src / 'danger')], succeeds=False, message='output overlaps source')
    run(['--install-root', str(work / 'build-ios/inside')], succeeds=False, message='build and install roots must be disjoint')
    run(['--jobs', '0'], succeeds=False, message='jobs must be an integer')
    checks.append('negative preflight: wrong vcpkg/Lua pins, uninitialized/dirty Lua, missing input/tool, unsafe/overlapping paths, invalid jobs')
print('PASS: shell syntax; ' + '\nPASS: '.join(checks))
print('Script SHA256: ' + hashlib.sha256(script_bytes).hexdigest())
print('LIMIT: fixtures prove wrapper behavior only; no native compilation, SDK validation, packaging, signing or installation.')
