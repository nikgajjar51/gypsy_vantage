"""Background poller: keeps a cache of each enabled unit's latest state."""
import threading
import time

from gypsy.ecoflow.normalize import normalize
from gypsy.ecoflow.status import derive


class Poller(threading.Thread):
    def __init__(self, client, units, poll_seconds=10, soc_source="pack"):
        super().__init__(daemon=True)
        self.client = client
        self.units = [u for u in units if u.get("enabled", True)]
        self.poll_seconds = poll_seconds
        self.soc_source = soc_source
        self.lock = threading.Lock()
        self.cache = {u["sn"]: {"n": None, "online": None, "last_seen": None, "error": None}
                      for u in self.units}
        self.last_ok = None      # last time the device list call succeeded
        self.error = None        # most recent whole-poll failure, if any
        self._halt = threading.Event()

    def stop(self):
        self._halt.set()

    def run(self):
        while not self._halt.is_set():
            started = time.time()
            try:
                self.poll_once()
            except Exception as e:  # network down, bad keys, etc.
                with self.lock:
                    self.error = f"{type(e).__name__}: {e}"
            self._halt.wait(max(1.0, self.poll_seconds - (time.time() - started)))

    def poll_once(self):
        devices = {d["sn"]: d for d in self.client.list_devices()}
        now = time.time()
        for u in self.units:
            sn = u["sn"]
            d = devices.get(sn)
            online = bool(d and d.get("online") == 1)
            entry = self.cache[sn]
            n, err = entry["n"], None
            # Only pull a full snapshot for units that are live. An offline unit's
            # snapshot is frozen, so fetch it once (for "last known") and stop.
            if d is not None and (online or n is None):
                try:
                    n = normalize(self.client.quota_all(sn))
                except Exception as e:
                    err = f"{type(e).__name__}: {e}"
            elif d is None:
                err = "not found on this EcoFlow account"
            with self.lock:
                entry["online"] = online
                entry["n"] = n
                entry["error"] = err
                if online:
                    entry["last_seen"] = now
        with self.lock:
            self.last_ok, self.error = now, None

    def snapshot(self):
        now = time.time()
        with self.lock:
            units = []
            for u in self.units:
                e = self.cache[u["sn"]]
                v = derive(e["n"], bool(e["online"]), self.soc_source)
                if e["online"] is None:           # not polled yet
                    v["state_label"] = "Connecting…"
                v.update(
                    sn=u["sn"], label=u["label"], role=u.get("role"), set=u.get("set"),
                    online=bool(e["online"]), error=e["error"],
                    age_s=None if e["last_seen"] is None else now - e["last_seen"],
                    pending=e["online"] is None,
                )
                units.append(v)
            return {
                "poll_seconds": self.poll_seconds,
                "poll_age_s": None if self.last_ok is None else now - self.last_ok,
                "poll_error": self.error,
                "units": units,
            }
