#!/bin/bash
# Revival for Wesnoth — build the App Store / TestFlight IPA.
#
# This is the STORE path. It is deliberately separate from the DEV path
# (ios/sign-and-install.sh):
#
#   DEV  (sign-and-install.sh): development profile; entitlements are
#        copied from the profile, including any iCloud keys. The current
#        device build uses local saves. Cross-device sync is unverified.
#   STORE (this script): App Store profile; the profile's wildcard
#        iCloud entitlements are SANITISED OUT before signing (Apple
#        rejected them with errors 90045/90046/90211 on 22 Dec 2026 —
#        the API-created profile carries "icloud-services=*" and
#        wildcard container arrays, which App Store validation does
#        not accept). Store builds therefore ship WITHOUT iCloud
#        entitlements until the container assignment story changes;
#        the game falls back to local saves, by design.
#        Do NOT "fix" this by copying the dev entitlements here.
#
# Everything else Apple's validator demanded on 22 Dec 2026 (six upload
# attempts, fixes 1–6) is folded in here or in ios/Info.plist:
#   - CFBundleSupportedPlatforms / UIRequiredDeviceCapabilities=arm64 /
#     NSBluetoothAlwaysUsageDescription / UIDeviceFamily: permanent in
#     ios/Info.plist (package-app.sh copies it into every bundle).
#   - True DT* toolchain stamps: derived LIVE below from the installed
#     Xcode/SDK (never hardcode — they must match the building tools).
#   - Icons: the loose bundle icons are flattened onto the opaque
#     navy background (ios/flatten-icons.py — App Store rejects alpha),
#     and a proper Assets.car is compiled with actool from
#     ios/Assets.xcassets; actool's partial plist supplies the
#     canonical CFBundleIcons keys (ios/merge-icon-keys.py).
#
# MUST run in the GUI session (LaunchAgent): SSH sessions cannot reach
# the signing keychain on this machine. Prerequisites:
#   - dist/Wesnoth.app built by ios/package-app.sh
#   - /tmp/wesnoth-revival-appstore-build6.mobileprovision — the owner
#     App Store profile with its concrete iCloud container entitlement.
#
# Usage: package-store-ipa.sh [build-number]
#   build-number defaults to the CFBundleVersion already in the
#   bundle's Info.plist; pass a fresh one for each new upload.
export HOME=/Users/aydinsareff-hibbert
set -u
W=/Volumes/Mac-Development/MacMini/wesnoth-revival
IOS_DIR=$W/src/ios
SRC_APP=${WESNOTH_SRC_APP:-$W/dist/Wesnoth.app}
PROFILE=${WESNOTH_PROFILE:-/tmp/wesnoth-revival-appstore-build6.mobileprovision}
STAGE=${WESNOTH_STAGE:-$HOME/wesnoth-tf-stage}
OUTDIR=${WESNOTH_OUTDIR:-$HOME/wesnoth-tf-out}
BUILD_NUMBER=${1:-}
PB=/usr/libexec/PlistBuddy
WORK=$(mktemp -d /tmp/wesnoth-store.XXXXXX)

echo "=== PACKAGE STORE IPA START $(date) ==="
[ -d "$SRC_APP" ] || { echo "ERROR: $SRC_APP missing — run ios/package-app.sh first"; exit 2; }
[ -f "$PROFILE" ] || { echo "ERROR: $PROFILE missing — run ios/make-appstore-profile.py"; exit 2; }

if [ -e "$STAGE" ]; then echo "ERROR: stage already exists; use a fresh unique WESNOTH_STAGE"; exit 2; fi
mkdir -p "$STAGE" "$OUTDIR"
cp -R "$SRC_APP" "$STAGE/Wesnoth.app"
APP=$STAGE/Wesnoth.app
PLIST=$APP/Info.plist

# Refresh the notices in the private store staging copy from this source
# tree's installed iOS vcpkg triplet before signing/archiving.
if [ ! -d "$APP/ThirdPartyNotices" ]; then
  python3 "$IOS_DIR/package-notices.py" \
    "$W/src/../vcpkg-installed-ios/arm64-ios-revival" \
    "$APP/ThirdPartyNotices"
fi

# --- Info.plist: validator keys (idempotent; they also live in the
# source plist now, this guards against a stale dist/ bundle) ---
$PB -c "Delete :UIDeviceFamily" "$PLIST" 2>/dev/null
$PB -c "Add :UIDeviceFamily array" "$PLIST"
$PB -c "Add :UIDeviceFamily:0 integer 2" "$PLIST"
$PB -c "Delete :DTPlatformName" "$PLIST" 2>/dev/null
$PB -c "Add :DTPlatformName string iphoneos" "$PLIST"
$PB -c "Delete :UIRequiredDeviceCapabilities" "$PLIST" 2>/dev/null
$PB -c "Add :UIRequiredDeviceCapabilities array" "$PLIST"
$PB -c "Add :UIRequiredDeviceCapabilities:0 string arm64" "$PLIST"
$PB -c "Delete :CFBundleSupportedPlatforms" "$PLIST" 2>/dev/null
$PB -c "Add :CFBundleSupportedPlatforms array" "$PLIST"
$PB -c "Add :CFBundleSupportedPlatforms:0 string iPhoneOS" "$PLIST"
$PB -c "Delete :NSBluetoothAlwaysUsageDescription" "$PLIST" 2>/dev/null
$PB -c "Add :NSBluetoothAlwaysUsageDescription string Wesnoth Revival may use Bluetooth to connect game controllers for playing the game." "$PLIST"
if [ -n "$BUILD_NUMBER" ]; then
  $PB -c "Set :CFBundleVersion $BUILD_NUMBER" "$PLIST"
fi
$PB -c "Print :CFBundleVersion" "$PLIST"

# --- True DT toolchain stamps, derived from the installed toolchain ---
XCODE_VER=$(xcodebuild -version | sed -n '1s/^Xcode //p')            # e.g. 27.3
XCODE_BUILD=$(xcodebuild -version | sed -n '2s/^Build version //p')  # e.g. 27C47
SDK_VER=$(xcrun --sdk iphoneos --show-sdk-version)                    # e.g. 27.3
SDK_BUILD=$(xcrun --sdk iphoneos --show-sdk-build-version)            # e.g. 24C60
HOST_BUILD=$(sw_vers -buildVersion)                                    # e.g. 26C62
DTXCODE=$(echo "$XCODE_VER" | awk -F. '{printf "%d%d0", $1, $2}')     # 27.3 -> 2730
echo "toolchain: Xcode $XCODE_VER ($XCODE_BUILD), SDK $SDK_VER ($SDK_BUILD), macOS build $HOST_BUILD, DTXcode $DTXCODE"
for kv in "DTSDKName string iphoneos$SDK_VER" "DTSDKBuild string $SDK_BUILD" \
          "DTPlatformBuild string $SDK_BUILD" "BuildMachineOSBuild string $HOST_BUILD" \
          "DTPlatformVersion string $SDK_VER" "DTXcode string $DTXCODE" \
          "DTXcodeBuild string $XCODE_BUILD" \
          "DTCompiler string com.apple.compilers.llvm.clang.1_0"; do
  set -- $kv
  $PB -c "Delete :$1" "$PLIST" 2>/dev/null
  $PB -c "Add :$1 $2 $3" "$PLIST"
done

# --- Icons: flatten the loose bundle icons, then compile the asset
# catalog from the repo's flattened icon set ---
python3 "$IOS_DIR/flatten-icons.py" "$APP" || { echo "ERROR: icon flatten failed"; exit 3; }
mkdir -p "$WORK/iconout"
xcrun actool "$IOS_DIR/Assets.xcassets" --compile "$WORK/iconout" \
  --platform iphoneos --minimum-deployment-target 17.0 \
  --app-icon AppIcon --target-device iphone --target-device ipad \
  --output-partial-info-plist "$WORK/iconout/partial.plist" \
  || { echo "ERROR: actool failed"; exit 3; }
cp "$WORK/iconout/Assets.car" "$APP/Assets.car"
cp "$WORK/iconout/AppIcon60x60@2x.png" "$APP/AppIcon60x60@2x.png"
cp "$WORK/iconout/AppIcon76x76@2x~ipad.png" "$APP/AppIcon76x76@2x~ipad.png"
python3 "$IOS_DIR/merge-icon-keys.py" "$PLIST" "$WORK/iconout/partial.plist" \
  || { echo "ERROR: icon key merge failed"; exit 3; }

# --- Entitlements: use the selected App Store profile as issued ---
security cms -D -i "$PROFILE" > "$WORK/profile.plist" 2>/dev/null
IDENTITY=$(python3 - "$WORK" <<'PYEOF'
import plistlib, hashlib, subprocess, re, sys
work = sys.argv[1]
with open(work + "/profile.plist", "rb") as f:
    prof = plistlib.load(f)
ent = dict(prof["Entitlements"])
expected = ["iCloud.com.pebblerocket.wesnothrevival"]
if ent.get("com.apple.developer.icloud-container-identifiers") != expected:
    raise SystemExit("selected profile does not carry the concrete owner iCloud container")
# ASC rejected two profile-only values during the build 6 upload: the
# development-container key is not supported in an App Store signature,
# and the profile's wildcard kvstore value is invalid for an app. Keep
# the concrete container, services and ubiquity-container array; derive
# the concrete kvstore identifier from the signed application identifier.
ent.pop("com.apple.developer.icloud-container-development-container-identifiers", None)
kv = ent.get("com.apple.developer.ubiquity-kvstore-identifier")
prefix = prof["TeamIdentifier"][0] + "."
if kv == prefix + "*":
    ent["com.apple.developer.ubiquity-kvstore-identifier"] = prefix + "com.pebblerocket.wesnothrevival"
# ASC additionally rejects wildcard service values and the profile's
# Development environment on an App Store upload. This app uses document
# saves in its ubiquity container, so emit the production values.
if ent.get("com.apple.developer.icloud-services") == "*":
    ent["com.apple.developer.icloud-services"] = ["CloudDocuments"]
environment = ent.get("com.apple.developer.icloud-container-environment")
if environment == "Development" or (isinstance(environment, list) and "Development" in environment):
    ent["com.apple.developer.icloud-container-environment"] = "Production"
with open(work + "/entitlements.plist", "wb") as f:
    plistlib.dump(ent, f)
print("entitlement keys kept:", sorted(ent.keys()), file=sys.stderr)
hashes = [hashlib.sha1(c).hexdigest().upper() for c in prof.get("DeveloperCertificates", [])]
out = subprocess.run(["security", "find-identity", "-v", "-p", "codesigning"],
                     capture_output=True, text=True).stdout
found = ""
for line in out.splitlines():
    m = re.search(r"\b([0-9A-F]{40})\b", line)
    if m and m.group(1) in hashes:
        found = m.group(1)
        break
print(found)
PYEOF
)
echo "IDENTITY=$IDENTITY"
if [ -z "$IDENTITY" ]; then echo "ERROR: no identity"; exit 21; fi

cp "$PROFILE" "$APP/embedded.mobileprovision"
/usr/bin/codesign -f -s "$IDENTITY" --entitlements "$WORK/entitlements.plist" "$APP"
echo "CODESIGN_EXIT=$?"
/usr/bin/codesign -v "$APP" && echo "VERIFY_OK"
/usr/bin/codesign -d --entitlements :- "$APP" > "$WORK/signed-entitlements.plist" 2>/dev/null
python3 - "$WORK/signed-entitlements.plist" <<'PYEOF'
import plistlib, sys
ent = plistlib.load(open(sys.argv[1], "rb"))
expected = ["iCloud.com.pebblerocket.wesnothrevival"]
assert ent.get("com.apple.developer.icloud-container-identifiers") == expected, ent
print("PACKAGED_ICLOUD_CONTAINER_OK", ent["com.apple.developer.icloud-container-identifiers"])
for key in ("com.apple.developer.icloud-services", "com.apple.developer.ubiquity-container-identifiers",
            "com.apple.developer.ubiquity-kvstore-identifier"):
    print(key, repr(ent.get(key, "<absent>")))
PYEOF

# --- Zip the IPA ---
VER=$($PB -c "Print :CFBundleShortVersionString" "$PLIST")
BUILD=$($PB -c "Print :CFBundleVersion" "$PLIST")
IPA="$OUTDIR/Wesnoth-Revival-$VER-build$BUILD.ipa"
mkdir -p "$STAGE/ipa/Payload"
# Symlink into Payload instead of a second full copy: zip follows the
# link and stores real contents, and the internal disk is too small
# for two staged copies of a ~540 MB bundle.
ln -s "$APP" "$STAGE/ipa/Payload/Wesnoth.app"
if [ -e "$IPA" ]; then echo "ERROR: IPA already exists; use a fresh unique WESNOTH_OUTDIR"; exit 2; fi
cd "$STAGE/ipa" && /usr/bin/zip -r -q "$IPA" Payload
echo "ZIP_EXIT=$?"
ls -la "$IPA"
shasum -a 256 "$IPA"

# --- Local audit: re-check the exact things the validator rejected ---
python3 - "$IPA" <<'PYEOF'
import plistlib, subprocess, sys, zipfile, io
ipa = sys.argv[1]
z = zipfile.ZipFile(ipa)
names = z.namelist()
app = [n for n in names if n.count("/") == 2 and n.endswith(".app/Info.plist")][0]
p = plistlib.loads(z.read(app))
checks = []
def chk(label, ok): checks.append((label, ok)); print(("PASS " if ok else "FAIL ") + label)
chk("UIDeviceFamily == [2]", p.get("UIDeviceFamily") == [2])
chk("CFBundleSupportedPlatforms == [iPhoneOS]", p.get("CFBundleSupportedPlatforms") == ["iPhoneOS"])
chk("UIRequiredDeviceCapabilities == [arm64]", p.get("UIRequiredDeviceCapabilities") == ["arm64"])
chk("NSBluetoothAlwaysUsageDescription present", bool(p.get("NSBluetoothAlwaysUsageDescription")))
for k in ["DTSDKName", "DTSDKBuild", "DTPlatformBuild", "BuildMachineOSBuild", "DTPlatformName", "DTPlatformVersion", "DTXcode", "DTXcodeBuild", "DTCompiler"]:
    chk(f"{k} present ({p.get(k)})", bool(p.get(k)))
icons = p.get("CFBundleIcons", {}).get("CFBundlePrimaryIcon", {})
chk("CFBundleIcons stems extension-less", icons.get("CFBundleIconFiles") == ["AppIcon60x60"] and icons.get("CFBundleIconName") == "AppIcon")
chk("no top-level CFBundleIconFiles", "CFBundleIconFiles" not in p)
root = app.rsplit("/", 1)[0] + "/"
chk("Assets.car in bundle", root + "Assets.car" in names)
notice_root = root + "ThirdPartyNotices/"
manifest_name = notice_root + "SHA256.json"
chk("ThirdPartyNotices SHA256 manifest in bundle", manifest_name in names)
if manifest_name in names:
    import hashlib, json
    manifest = json.loads(z.read(manifest_name))
    chk("all notice files and SHA-256 values match", all(
        notice_root + name in names and hashlib.sha256(z.read(notice_root + name)).hexdigest() == digest
        for name, digest in manifest.items()))
    chk("119 notices included", len(manifest) == 119)
data = z.read(root + "AppIcon1024.png")
chk("AppIcon1024 opaque (PNG colortype 2)", data[25] == 2)
print("AUDIT:", "ALL PASS" if all(ok for _, ok in checks) else "FAILURES PRESENT")
sys.exit(0 if all(ok for _, ok in checks) else 4)
PYEOF
echo "AUDIT_EXIT=$?"
echo "=== PACKAGE STORE IPA DONE $(date) ==="
