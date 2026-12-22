#!/usr/bin/env python3
"""Create (or reuse) an App Store provisioning profile for Wesnoth Revival.
Modeled on src/ios/make-profile.py (same ASC account key)."""
import base64, json, sys
from urllib.parse import quote

import os
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "make-profile.py")
src = open(SRC).read()
defs = src.split("def main")[0]
ns = {}
exec(defs, ns)
call = ns["call"]
ACCOUNT = ns["ACCOUNT"]
BUNDLE_ID = ns["BUNDLE_ID"]
make_jwt = ns["make_jwt"]

cfg = json.load(open(ACCOUNT))
tok = make_jwt(cfg)

res = call(tok, "GET", f"/v1/bundleIds?filter[identifier]={BUNDLE_ID}&limit=5")
bundle_id = res["data"][0]["id"]
print("bundle id:", bundle_id)

res = call(tok, "GET", "/v1/certificates?filter[certificateType]=DISTRIBUTION&limit=20")
certs = [c["id"] for c in res["data"]]
print("distribution certificates:", certs)

NAME = "Wesnoth Revival App Store"
res = call(tok, "GET", f"/v1/profiles?filter[name]={quote(NAME)}&limit=5")
if res["data"]:
    prof = res["data"][0]
    print("profile exists:", prof["id"], prof["attributes"]["uuid"], prof["attributes"].get("profileState"))
    content = prof["attributes"]["profileContent"]
else:
    body = {"data": {"type": "profiles",
                     "attributes": {"name": NAME, "profileType": "IOS_APP_STORE"},
                     "relationships": {
                         "bundleId": {"data": {"type": "bundleIds", "id": bundle_id}},
                         "certificates": {"data": [{"type": "certificates", "id": c} for c in certs]},
                     }}}
    res = call(tok, "POST", "/v1/profiles", body)
    prof = res["data"]
    print("profile created:", prof["id"], prof["attributes"]["uuid"], prof["attributes"].get("profileState"))
    content = prof["attributes"]["profileContent"]

raw = base64.b64decode(content)
out = "/tmp/wesnoth-revival-appstore.mobileprovision"
open(out, "wb").write(raw)
uuid = prof["attributes"]["uuid"]
xpath = f"/Users/aydinsareff-hibbert/Library/Developer/Xcode/UserData/Provisioning Profiles/{uuid}.mobileprovision"
open(xpath, "wb").write(raw)
print("saved:", out, "and", xpath)
