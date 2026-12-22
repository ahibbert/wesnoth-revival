#!/usr/bin/env python3
"""Enable the iCloud capability on the Wesnoth Revival bundle id via
the App Store Connect API and regenerate the development profile,
printing the iCloud entitlements the new profile carries.

NOTE: the ASC API can enable the capability (this script does that),
but it cannot ASSIGN an iCloud container to the App ID — the valid
settings keys for the ICLOUD capability are only ICLOUD_VERSION,
DATA_PROTECTION_PERMISSION_LEVEL and APPLE_ID_AUTH_APP_CONSENT
(verified 2026-12-22: a PATCH with an ICLOUD_CONTAINERS setting is
rejected with 409). Until a container (iCloud.<bundle id>) is assigned
in the developer portal (Identifiers -> App ID -> iCloud -> Edit) or
by Xcode automatic signing, regenerated profiles carry EMPTY
com.apple.developer.icloud-container-identifiers arrays and the game
falls back to local-only saves. Once a container exists, re-run this
script, then sign-and-install.sh picks the entitlements up from the
profile automatically.

Reuses make-profile.py's JWT/API helpers. Idempotent.
"""
import importlib.util
import json
import os
import plistlib
import sys
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("make_profile", os.path.join(HERE, "make-profile.py"))
mp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mp)


def main():
    cfg = json.load(open(mp.ACCOUNT))
    token = mp.make_jwt(cfg)

    res = mp.call(token, "GET", f"/v1/bundleIds?filter[identifier]={mp.BUNDLE_ID}&limit=5")
    bundle_id = res["data"][0]["id"]
    print("bundle id:", bundle_id)

    # NOTE: the relationship endpoint rejects a limit parameter.
    res = mp.call(token, "GET", f"/v1/bundleIds/{bundle_id}/bundleIdCapabilities")
    caps = [c["attributes"]["capabilityType"] for c in res["data"]]
    print("existing capabilities:", caps)

    if "ICLOUD" not in caps:
        body = {
            "data": {
                "type": "bundleIdCapabilities",
                "attributes": {
                    "capabilityType": "ICLOUD",
                    "settings": [
                        {
                            "key": "ICLOUD_VERSION",
                            "options": [{"key": "XCODE_6", "enabled": True}],
                        }
                    ],
                },
                "relationships": {
                    "bundleId": {"data": {"type": "bundleIds", "id": bundle_id}}
                },
            }
        }
        res = mp.call(token, "POST", "/v1/bundleIdCapabilities", body)
        print("ICLOUD capability created:", res["data"]["id"])
    else:
        print("ICLOUD already enabled")

    # Delete the existing profile so make-profile.py regenerates it
    # with the new entitlements baked in.
    res = mp.call(token, "GET", f"/v1/profiles?filter[name]={quote(mp.PROFILE_NAME)}&limit=5")
    for prof in res["data"]:
        try:
            mp.call(token, "DELETE", f"/v1/profiles/{prof['id']}")
        except Exception:
            pass  # 204 No Content: the delete landed; the helper can't parse an empty body.
        print("deleted old profile:", prof["id"])

    rc = mp.main()
    print("make-profile rc:", rc)

    raw = open(mp.OUT, "rb").read()
    start = raw.index(b"<?xml")
    end = raw.index(b"</plist>") + len(b"</plist>")
    prof = plistlib.loads(raw[start:end])
    ent = prof["Entitlements"]
    for key in sorted(ent):
        if "icloud" in key or "ubiquity" in key or "application-identifier" in key:
            print("ENT", key, "=", ent[key])
    print("profile uuid:", prof["UUID"])
    return rc


if __name__ == "__main__":
    sys.exit(main())
