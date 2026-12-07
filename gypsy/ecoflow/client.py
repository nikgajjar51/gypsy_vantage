"""Thin, read-only client for the EcoFlow IoT Open Platform (REST)."""
import hashlib
import hmac
import random
import time

import requests


class EcoFlowError(Exception):
    pass


class EcoFlowClient:
    def __init__(self, access_key, secret_key, host="https://api.ecoflow.com", timeout=20):
        if not access_key or not secret_key:
            raise EcoFlowError(
                "Missing ECOFLOW_ACCESS_KEY / ECOFLOW_SECRET_KEY. "
                "Copy .env.example to .env and fill them in."
            )
        self.access_key = access_key
        self.secret_key = secret_key
        self.host = host.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()

    def _get(self, path, params=None):
        params = params or {}
        nonce = str(random.randint(100000, 999999))
        timestamp = str(int(time.time() * 1000))
        parts = [f"{k}={params[k]}" for k in sorted(params)]
        parts += [f"accessKey={self.access_key}", f"nonce={nonce}", f"timestamp={timestamp}"]
        sign = hmac.new(
            self.secret_key.encode(), "&".join(parts).encode(), hashlib.sha256
        ).hexdigest()
        headers = {"accessKey": self.access_key, "nonce": nonce,
                   "timestamp": timestamp, "sign": sign}
        resp = self.session.get(self.host + path, params=params,
                                headers=headers, timeout=self.timeout)
        resp.raise_for_status()
        body = resp.json()
        if str(body.get("code")) != "0":
            raise EcoFlowError(f"{path}: code {body.get('code')} {body.get('message')}")
        return body.get("data")

    def list_devices(self):
        return self._get("/iot-open/sign/device/list") or []

    def quota_all(self, sn):
        return self._get("/iot-open/sign/device/quota/all", {"sn": sn}) or {}
