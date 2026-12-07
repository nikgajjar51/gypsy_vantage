#!/usr/bin/env python3
"""
EcoFlow discovery script (read-only).

Lists every device on the account and saves each device's full "quota"
snapshot to JSON so we can see exactly which data fields your Delta 2 Max
units report. Nothing here sends commands to the devices.

Setup:
    pip install requests
    export ECOFLOW_ACCESS_KEY=uQw0cgrdUPK2dMWSuZi9ab8J25ABSUC3
    export ECOFLOW_SECRET_KEY=AyP0LfpJjQ0unluopfRIlyZHGGihIZqd
    # optional: US/global is the default; set to https://api-e.ecoflow.com for EU
    export ECOFLOW_API_HOST="https://api.ecoflow.com"

Run:
    python ecoflow_discover.py
"""
import hashlib
import hmac
import json
import os
import random
import sys
import time
from datetime import datetime, timezone

import requests

HOST = os.environ.get("ECOFLOW_API_HOST", "https://api.ecoflow.com")
ACCESS_KEY = os.environ.get("ECOFLOW_ACCESS_KEY")
SECRET_KEY = os.environ.get("ECOFLOW_SECRET_KEY")


def signed_get(path, params=None):
    """GET with EcoFlow's HMAC-SHA256 signature headers."""
    params = params or {}
    nonce = str(random.randint(100000, 999999))
    timestamp = str(int(time.time() * 1000))

    # Sign string: query params sorted by key, then accessKey, nonce, timestamp
    parts = [f"{k}={params[k]}" for k in sorted(params)]
    parts += [f"accessKey={ACCESS_KEY}", f"nonce={nonce}", f"timestamp={timestamp}"]
    sign = hmac.new(
        SECRET_KEY.encode(), "&".join(parts).encode(), hashlib.sha256
    ).hexdigest()

    headers = {
        "accessKey": ACCESS_KEY,
        "nonce": nonce,
        "timestamp": timestamp,
        "sign": sign,
    }
    resp = requests.get(HOST + path, params=params, headers=headers, timeout=20)
    resp.raise_for_status()
    return resp.json()


def main():
    if not ACCESS_KEY or not SECRET_KEY:
        sys.exit("Set ECOFLOW_ACCESS_KEY and ECOFLOW_SECRET_KEY first.")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    outdir = f"ecoflow_dump_{stamp}"
    os.makedirs(outdir, exist_ok=True)

    # 1) Device list
    listing = signed_get("/iot-open/sign/device/list")
    with open(f"{outdir}/device_list.json", "w") as f:
        json.dump(listing, f, indent=2)
    print("Device list response code:", listing.get("code"), listing.get("message"))

    devices = listing.get("data") or []
    print(f"Found {len(devices)} device(s):")
    for d in devices:
        print("  ", json.dumps(d))

    # 2) Full quota snapshot per device
    for d in devices:
        sn = d.get("sn")
        if not sn:
            continue
        snap = signed_get("/iot-open/sign/device/quota/all", {"sn": sn})
        with open(f"{outdir}/quota_{sn}.json", "w") as f:
            json.dump(snap, f, indent=2, sort_keys=True)
        data = snap.get("data") or {}
        print(f"\n{sn}: {len(data)} quota keys (code {snap.get('code')})")

    print(f"\nSaved to ./{outdir}/")
    print("Offline units may return empty or stale data; note which ones did.")


if __name__ == "__main__":
    main()
