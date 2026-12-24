#!/usr/bin/env python3
"""Create an iPhone-only development profile for the Wesnoth devpass app ID.

Uses the existing private ASC API credentials through make-profile.py helpers.
No credentials or profile bytes are printed. Profiles are stored mode 0600.
"""
import argparse
import base64
import importlib.util
import json
import os
from pathlib import Path
import sys
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("wesnoth_make_profile", HERE / "make-profile.py")
mp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mp)

TEAM = "Z8RNM9MW75"
DEVICE_UDID = "00008140-000C31683A01801C"
DEFAULT_BUNDLE = "com.pebblerocket.wesnothrevival.devpass"
PROFILE_NAME = "Wesnoth Revival Devpass iPhone"


def relationship_has_bundle(data, bundle_id):
    # ASC returns a single object for this to-one relationship, rather than
    # an array. Accept either shape so the check remains explicit and stable.
    entries = data if isinstance(data, list) else ([data] if isinstance(data, dict) else [])
    return len(entries) == 1 and entries[0].get("id") == bundle_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-id", default=DEFAULT_BUNDLE)
    parser.add_argument("--profile-name", default=PROFILE_NAME)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    cfg = json.loads(Path(mp.ACCOUNT).read_text())
    token = mp.make_jwt(cfg)
    candidates = [args.bundle_id]
    if args.bundle_id == DEFAULT_BUNDLE:
        candidates += [DEFAULT_BUNDLE + suffix for suffix in ("1", "2", "3")]

    bundle = None
    selected = None
    for identifier in candidates:
        res = mp.call(token, "GET", f"/v1/bundleIds?filter[identifier]={quote(identifier)}&limit=5")
        if res["data"]:
            bundle = res["data"][0]
            selected = identifier
            break
        try:
            res = mp.call(token, "POST", "/v1/bundleIds", {"data": {"type": "bundleIds", "attributes": {
                "identifier": identifier, "name": "Wesnoth Revival Devpass", "platform": "IOS"}}})
            bundle = res["data"]
            selected = identifier
            break
        except Exception as exc:
            if identifier == candidates[-1]:
                raise
            print(f"Bundle identifier unavailable ({type(exc).__name__}); trying next devpass variant", file=sys.stderr)
    if not bundle or not selected:
        raise RuntimeError("No devpass bundle identifier available")

    certs = mp.call(token, "GET", "/v1/certificates?filter[certificateType]=DEVELOPMENT&limit=200")["data"]
    if not certs:
        raise RuntimeError("No development signing certificates available")
    devices = mp.call(token, "GET", f"/v1/devices?filter[udid]={DEVICE_UDID}&limit=5")["data"]
    if len(devices) != 1:
        raise RuntimeError("Expected the registered iPhone device exactly once")

    profiles = mp.call(token, "GET", f"/v1/profiles?filter[name]={quote(args.profile_name)}&limit=10")["data"]
    profile = None
    for candidate in profiles:
        rel = mp.call(token, "GET", f"/v1/profiles/{candidate['id']}/bundleId")["data"]
        if relationship_has_bundle(rel, bundle["id"]):
            profile = candidate
            break
    if profile is None:
        res = mp.call(token, "POST", "/v1/profiles", {"data": {
            "type": "profiles",
            "attributes": {"name": args.profile_name, "profileType": "IOS_APP_DEVELOPMENT"},
            "relationships": {
                "bundleId": {"data": {"type": "bundleIds", "id": bundle["id"]}},
                "certificates": {"data": [{"type": "certificates", "id": c["id"]} for c in certs]},
                "devices": {"data": [{"type": "devices", "id": devices[0]["id"]}]}
            }
        }})
        profile = res["data"]
        rel = mp.call(token, "GET", f"/v1/profiles/{profile['id']}/bundleId")["data"]
        if not relationship_has_bundle(rel, bundle["id"]):
            raise RuntimeError("Created profile does not match the selected bundle ID")

    raw = base64.b64decode(profile["attributes"]["profileContent"])
    args.output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
    uuid = profile["attributes"]["uuid"]
    xcode_dir = Path.home() / "Library/Developer/Xcode/UserData/Provisioning Profiles"
    xcode_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    xcode_profile = xcode_dir / f"{uuid}.mobileprovision"
    fd = os.open(xcode_profile, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)

    import plistlib
    decoded = __import__("subprocess").run(["/usr/bin/security", "cms", "-D", "-i", str(args.output)],
                                           check=True, stdout=__import__("subprocess").PIPE).stdout
    ent = plistlib.loads(decoded)["Entitlements"]
    expected = TEAM + "." + selected
    if ent.get("application-identifier") != expected or ent.get("com.apple.developer.team-identifier") != TEAM:
        raise RuntimeError("Profile team or application identifier mismatch")
    print(json.dumps({"bundle_id": selected, "team_id": TEAM, "profile_name": args.profile_name,
                      "profile_uuid": uuid, "profile_path": str(args.output),
                      "xcode_profile_path": str(xcode_profile), "device_udid": DEVICE_UDID,
                      "application_identifier_verified": expected}, indent=2))


if __name__ == "__main__":
    main()
