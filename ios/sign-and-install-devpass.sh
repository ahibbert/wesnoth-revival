#!/bin/bash
# Sign an isolated Wesnoth devpass variant and optionally install it on iPhone.
# This script is intended to run from the signed-in GUI LaunchAgent session.
set -euo pipefail
umask 077

LIVE_BUNDLE_ID='com.pebblerocket.wesnothrevival'
DEFAULT_BUNDLE_ID='com.pebblerocket.wesnothrevival.devpass'
TEAM_ID='Z8RNM9MW75'
IDENTITY='1D3FBBD2762DE7B0157CDEF3344AC6DA12B50755'
DEVICE_UDID='00008140-000C31683A01801C'
SOURCE_APP='/Volumes/Mac-Development/MacMini/wesnoth-revival/logs/ios-review-20261224/native52/device86/dist/Wesnoth.app'
PROFILE=''
BUNDLE_ID="$DEFAULT_BUNDLE_ID"
STAGE='/Volumes/Mac-Development/MacMini/wesnoth-revival/logs/ios-review-20261225/devpass/signed-stage'
DO_INSTALL=0
ALLOW_LIVE=0
REUSE_SIGNED_STAGE=0
REPLACE_VARIANT=0

while (($#)); do
  case "$1" in
    --bundle-id) BUNDLE_ID="$2"; shift 2 ;;
    --profile) PROFILE="$2"; shift 2 ;;
    --source-app) SOURCE_APP="$2"; shift 2 ;;
    --stage) STAGE="$2"; shift 2 ;;
    --install) DO_INSTALL=1; shift ;;
    --reuse-signed-stage) REUSE_SIGNED_STAGE=1; shift ;;
    --replace-existing-variant) REPLACE_VARIANT=1; shift ;;
    --allow-live-owner-app) ALLOW_LIVE=1; shift ;;
    *) echo "unknown argument: $1" >&2; exit 64 ;;
  esac
done

if [[ "$BUNDLE_ID" == "$LIVE_BUNDLE_ID" && "$ALLOW_LIVE" != 1 ]]; then
  echo "REFUSED: live owner bundle ID requires --allow-live-owner-app" >&2
  exit 65
fi
if [[ "$BUNDLE_ID" != "$LIVE_BUNDLE_ID" && "$BUNDLE_ID" != *.devpass && "$BUNDLE_ID" != *.devpass[0-9] ]]; then
  echo "REFUSED: bundle ID must be a devpass variant" >&2
  exit 66
fi
[[ -d "$SOURCE_APP" && -f "$SOURCE_APP/Info.plist" ]] || { echo 'source app is missing' >&2; exit 68; }
SOURCE_ID=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$SOURCE_APP/Info.plist")
[[ "$SOURCE_ID" == "$LIVE_BUNDLE_ID" ]] || { echo "unexpected source bundle: $SOURCE_ID" >&2; exit 70; }
APP="$STAGE/Wesnoth.app"
if ((REUSE_SIGNED_STAGE)); then
  [[ -d "$APP" && -f "$APP/embedded.mobileprovision" ]] || { echo 'signed stage is missing' >&2; exit 69; }
  /usr/bin/codesign --verify --deep --strict --verbose=2 "$APP"
else
  [[ -n "$PROFILE" && -f "$PROFILE" ]] || { echo 'profile file is missing' >&2; exit 67; }
  [[ ! -e "$STAGE" ]] || { echo "REFUSED: stage already exists: $STAGE" >&2; exit 69; }
  mkdir -m 700 "$STAGE"
  /usr/bin/ditto "$SOURCE_APP" "$APP"
  /usr/bin/security cms -D -i "$PROFILE" > "$STAGE/profile.plist"
fi

PROFILE_PLIST="$STAGE/profile.plist"
if ((REUSE_SIGNED_STAGE)); then
  /usr/bin/security cms -D -i "$APP/embedded.mobileprovision" > "$STAGE/reused-profile.plist"
  PROFILE_PLIST="$STAGE/reused-profile.plist"
fi
/usr/bin/python3 - "$PROFILE_PLIST" "$BUNDLE_ID" "$TEAM_ID" "$DEVICE_UDID" "$IDENTITY" <<'PY'
import datetime, hashlib, plistlib, subprocess, sys
path, bundle, team, device, identity = sys.argv[1:]
with open(path, 'rb') as f: p = plistlib.load(f)
e = p['Entitlements']
if e.get('application-identifier') != team + '.' + bundle: raise SystemExit('profile app identifier mismatch')
if e.get('com.apple.developer.team-identifier') != team: raise SystemExit('profile team mismatch')
if device not in p.get('ProvisionedDevices', []): raise SystemExit('profile does not include target iPhone')
if p.get('ExpirationDate') is None or p['ExpirationDate'] <= datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None): raise SystemExit('profile expired')
want = identity.upper()
hashes = {hashlib.sha1(c).hexdigest().upper() for c in p.get('DeveloperCertificates', [])}
if want not in hashes: raise SystemExit('signing identity is absent from profile')
ent = {'application-identifier': e['application-identifier'],
       'com.apple.developer.team-identifier': team, 'get-task-allow': True,
       'keychain-access-groups': e.get('keychain-access-groups', [])}
for k in ('com.apple.developer.icloud-container-identifiers',
          'com.apple.developer.icloud-container-development-container-identifiers',
          'com.apple.developer.ubiquity-container-identifiers',
          'com.apple.developer.icloud-services', 'com.apple.developer.ubiquity-kvstore-identifier'):
    if k in e: ent[k] = e[k]
with open(sys.argv[1] + '.entitlements', 'wb') as f: plistlib.dump(ent, f)
PY

if ((!REUSE_SIGNED_STAGE)); then
  /usr/libexec/PlistBuddy -c "Set :CFBundleIdentifier $BUNDLE_ID" "$APP/Info.plist"
  /bin/cp "$PROFILE" "$APP/embedded.mobileprovision"
  /usr/bin/codesign --force --sign "$IDENTITY" --entitlements "$STAGE/profile.plist.entitlements" --timestamp=none "$APP"
fi
/usr/bin/codesign --verify --deep --strict --verbose=2 "$APP"
SIGNED_ID=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$APP/Info.plist")
[[ "$SIGNED_ID" == "$BUNDLE_ID" ]] || { echo 'signed bundle identifier mismatch' >&2; exit 71; }

echo "SIGN_OK bundle=$SIGNED_ID team=$TEAM_ID version=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$APP/Info.plist") build=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleVersion' "$APP/Info.plist") app=$APP"
if ((DO_INSTALL)); then
  /usr/bin/xcrun devicectl device info apps --device "$DEVICE_UDID" --bundle-id "$LIVE_BUNDLE_ID" --json-output "$STAGE/live-before.json"
  /usr/bin/xcrun devicectl device info apps --device "$DEVICE_UDID" --bundle-id "$BUNDLE_ID" --json-output "$STAGE/variant-before.json"
  if ((REPLACE_VARIANT)); then REPLACE_MODE=allow-replace; else REPLACE_MODE=require-fresh; fi
  /usr/bin/python3 - "$STAGE/live-before.json" "$STAGE/variant-before.json" "$LIVE_BUNDLE_ID" "$BUNDLE_ID" "$REPLACE_MODE" <<'PY'
import json,sys
def rows(path):
    x=json.load(open(path)); return x.get('result',{}).get('apps',x.get('apps',[]))
def exact(path,b): return [a for a in rows(path) if a.get('bundleIdentifier')==b or a.get('bundleID')==b or a.get('identifier')==b]
live_path, variant_path, live, variant, mode=sys.argv[1:]
if len(exact(live_path,live)) != 1: raise SystemExit('refusing install because live owner app is absent or ambiguous')
if exact(variant_path,variant) and mode != 'allow-replace': raise SystemExit('variant already installed; explicit --replace-existing-variant is required')
if not exact(variant_path,variant) and mode == 'allow-replace': raise SystemExit('replace mode requested but devpass variant is absent')
print('INSTALL_PREFLIGHT_OK live_owner_present=true variant_mode='+mode)
PY
  /usr/bin/xcrun devicectl device install app --device "$DEVICE_UDID" "$APP" --json-output "$STAGE/install.json"
  /usr/bin/xcrun devicectl device info apps --device "$DEVICE_UDID" --bundle-id "$LIVE_BUNDLE_ID" --json-output "$STAGE/live-after.json"
  /usr/bin/xcrun devicectl device info apps --device "$DEVICE_UDID" --bundle-id "$BUNDLE_ID" --json-output "$STAGE/variant-after.json"
  /usr/bin/python3 - "$STAGE/live-before.json" "$STAGE/live-after.json" "$STAGE/variant-before.json" "$STAGE/variant-after.json" "$LIVE_BUNDLE_ID" "$BUNDLE_ID" "$REPLACE_MODE" <<'PY'
import json, sys
def rows(path):
    x=json.load(open(path)); return x.get('result',{}).get('apps',x.get('apps',[]))
def exact(path,b):
    out=[]
    for a in rows(path):
        if a.get('bundleIdentifier')==b or a.get('bundleID')==b or a.get('identifier')==b: out.append(a)
    return out
before,after,vbefore,vafter=sys.argv[1:5]; live,variant,replace_mode=sys.argv[5:]
lb,la=exact(before,live),exact(after,live)
if len(lb)!=1 or len(la)!=1: raise SystemExit('live owner app is not present exactly once before and after')
if lb[0] != la[0]: raise SystemExit('live owner app metadata changed during variant install')
if exact(vbefore,variant) and replace_mode != 'allow-replace': raise SystemExit('variant was already installed; pass --replace-existing-variant only for an intentional devpass update')
if not exact(vbefore,variant) and replace_mode == 'allow-replace': raise SystemExit('refusing replace mode because the devpass variant is not installed')
if len(exact(vafter,variant))!=1: raise SystemExit('variant app missing after install')
print('INSTALL_OK live_owner_metadata_unchanged=true variant_present=true')
PY
fi
