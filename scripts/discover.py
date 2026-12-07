"""
Read-only discovery: list devices and save each full quota snapshot to data/dumps/.
Run from the project root:  python scripts/discover.py
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from gypsy.ecoflow.client import EcoFlowClient  # noqa: E402


def main():
    load_dotenv(ROOT / ".env")
    client = EcoFlowClient(os.environ.get("ECOFLOW_ACCESS_KEY"),
                           os.environ.get("ECOFLOW_SECRET_KEY"),
                           os.environ.get("ECOFLOW_API_HOST", "https://api.ecoflow.com"))
    out = ROOT / "data" / "dumps" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=True)
    devices = client.list_devices()
    (out / "device_list.json").write_text(json.dumps({"data": devices}, indent=2))
    for d in devices:
        print(d)
        q = client.quota_all(d["sn"])
        (out / f"quota_{d['sn']}.json").write_text(json.dumps({"data": q}, indent=2, sort_keys=True))
    print("Saved to", out)


if __name__ == "__main__":
    main()
