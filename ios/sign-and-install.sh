#!/bin/bash
# Revival for Wesnoth — sign the packaged app and install it on the
# two test devices, then launch it on each with console capture.
#
# MUST run in the GUI session (LaunchAgent): SSH sessions cannot use
# the signing keychain on this machine. Output goes to the log named
# in the LaunchAgent's StandardOutPath.
export HOME=/Users/aydinsareff-hibbert
W=/Volumes/Mac-Development/MacMini/wesnoth-revival
APP=$W/dist/Wesnoth.app
PROFILE=/tmp/wesnoth-revival-dev.mobileprovision
IDENTITY=1D3FBBD2762DE7B0157CDEF3344AC6DA12B50755
BUNDLE_ID=com.pebblerocket.wesnothrevival
IPAD=00008122-001848C43A9A801C
IPHONE=00008140-000C31683A01801C

echo "=== SIGN+INSTALL START $(date) ==="

# Stage the app onto the internal disk: processes in this GUI agent
# cannot write to the external work volume (TCC), and codesign must
# write into the bundle.
STAGE=$HOME/wesnoth-stage
rm -rf "$STAGE"
mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/Wesnoth.app"
APP=$STAGE/Wesnoth.app
echo "staged at $APP"

# Entitlements derived from the provisioning profile.
security cms -D -i "$PROFILE" > /tmp/wesnoth-profile.plist 2>/dev/null
python3 - <<'PYEOF'
import plistlib
with open("/tmp/wesnoth-profile.plist", "rb") as f:
    prof = plistlib.load(f)
ent_src = prof["Entitlements"]
ent = {
    "application-identifier": ent_src["application-identifier"],
    "com.apple.developer.team-identifier": ent_src["com.apple.developer.team-identifier"],
    "get-task-allow": True,
    "keychain-access-groups": ent_src.get("keychain-access-groups", []),
}
# Revival: pass the iCloud entitlements through from the profile
# when present, so assigning a container in the portal only needs a
# profile regeneration — no script change. Empty arrays (no
# container assigned yet) are valid and keep the game's local-only
# fallback in force.
for key in (
    "com.apple.developer.icloud-container-identifiers",
    "com.apple.developer.icloud-container-development-container-identifiers",
    "com.apple.developer.ubiquity-container-identifiers",
    "com.apple.developer.icloud-services",
    "com.apple.developer.ubiquity-kvstore-identifier",
):
    if key in ent_src:
        ent[key] = ent_src[key]
with open("/tmp/wesnoth-entitlements.plist", "wb") as f:
    plistlib.dump(ent, f)
# Confirm the signing identity's certificate is in the profile.
import hashlib
certs = prof.get("DeveloperCertificates", [])
hashes = [hashlib.sha1(c).hexdigest().upper() for c in certs]
print("profile certs:", len(certs))
print("identity in profile:", "1D3FBBD2762DE7B0157CDEF3344AC6DA12B50755" in hashes)
PYEOF

cp "$PROFILE" "$APP/embedded.mobileprovision"
/usr/bin/codesign -f -s $IDENTITY --entitlements /tmp/wesnoth-entitlements.plist --timestamp=none "$APP"
echo "CODESIGN_EXIT=$?"
/usr/bin/codesign -v "$APP" && echo "VERIFY_OK"

for DEV in $IPAD $IPHONE; do
  echo "=== DEVICE $DEV ==="
  /usr/bin/xcrun devicectl device install app --device $DEV "$APP"
  echo "INSTALL_EXIT=$?"
  /usr/bin/xcrun devicectl device info apps --device $DEV 2>/dev/null | grep -i -A1 wesnoth
  echo "--- launch with console (30s) ---"
  /usr/bin/xcrun devicectl device process launch --device $DEV --terminate-existing --console $BUNDLE_ID > /tmp/wesnoth-console-$DEV.log 2>&1 &
  LPID=$!
  sleep 30
  kill $LPID 2>/dev/null
  wait $LPID 2>/dev/null
  tail -40 /tmp/wesnoth-console-$DEV.log
  echo "--- processes ---"
  /usr/bin/xcrun devicectl device info processes --device $DEV 2>/dev/null | grep -i wesnoth
  echo "--- app data container ---"
  rm -rf /tmp/wesnoth-container-$DEV
  /usr/bin/xcrun devicectl device copy from --device $DEV --domain-type appDataContainer --domain-identifier $BUNDLE_ID --source . --destination /tmp/wesnoth-container-$DEV 2>&1 | tail -2
  find /tmp/wesnoth-container-$DEV -maxdepth 4 2>/dev/null | head -30
done

echo "=== SIGN+INSTALL DONE $(date) ==="
