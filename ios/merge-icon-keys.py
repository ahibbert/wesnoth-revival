"""Merge actool's partial Info.plist icon keys (CFBundleIcons /
CFBundleIcons~ipad, extension-less stems) into an app Info.plist and
drop the top-level CFBundleIconFiles key, matching the layout Apple's
validator accepted for the TestFlight build (fix6, 22 Dec 2026).
"""
import plistlib, sys
app_plist_path, partial_path = sys.argv[1], sys.argv[2]
with open(partial_path, "rb") as f:
    partial = plistlib.load(f)
with open(app_plist_path, "rb") as f:
    app = plistlib.load(f)
for k in ("CFBundleIcons", "CFBundleIcons~ipad"):
    if k in partial:
        app[k] = partial[k]
app.pop("CFBundleIconFiles", None)
with open(app_plist_path, "wb") as f:
    plistlib.dump(app, f)
print("icon keys merged:", {k: app[k] for k in ("CFBundleIcons", "CFBundleIcons~ipad") if k in app})
