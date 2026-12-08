"""Run from the project root:  python -m unittest discover -s tests -v"""
import json
import sys
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
S = ROOT / "tests" / "samples"

from gypsy.dashboard.poller import Poller          # noqa: E402
from gypsy.dashboard.server import make_server     # noqa: E402
from gypsy.ecoflow.normalize import normalize      # noqa: E402
from gypsy.ecoflow.status import derive            # noqa: E402

SN = {"SND A": "R351ZAB4HFCR0221", "VDO A": "R351ZAB4HFCR0246",
      "SND B": "R351ZAB4HFCR0324", "VDO B": "R351ZAB4HFCR0145"}
DEVICES = json.loads((S / "device_list.json").read_text())["data"]


def load(sn):
    return normalize(json.loads((S / f"quota_{sn}.json").read_text())["data"])


def online(sn):
    return next(d["online"] for d in DEVICES if d["sn"] == sn) == 1


class RealSnapshots(unittest.TestCase):
    def test_vdo_b_on_battery(self):
        d = derive(load(SN["VDO B"]), online(SN["VDO B"]))
        self.assertEqual(d["state"], "battery")
        self.assertEqual(d["time_label"], "7h 53m")       # 473 min
        self.assertEqual((d["watts_in"], d["watts_out"]), (0, 174))

    def test_snd_b_charging(self):
        d = derive(load(SN["SND B"]), online(SN["SND B"]))
        self.assertEqual(d["state"], "charging")
        self.assertEqual(d["time_sub"], "28 min to full")
        self.assertEqual((d["watts_in"], d["watts_out"]), (1692, 207))

    def test_offline_units_have_no_live_numbers(self):
        for k in ("SND A", "VDO A"):
            d = derive(load(SN[k]), online(SN[k]))
            self.assertEqual(d["state"], "offline")
            self.assertIsNone(d["watts_in"])
            self.assertIsNone(d["time_label"])
            self.assertTrue(d["soc_is_last_known"])

    def test_snd_a_would_read_fully_charged_if_online(self):
        self.assertEqual(derive(load(SN["SND A"]), True)["state"], "full")


class Rules(unittest.TestCase):
    base = dict(soc_pack=50, soc_display=50, soc_pd=50, state="idle", watts_in=0,
                watts_out=0, dsg_remain_min=None, chg_remain_min=None)

    def d(self, **kw):
        return derive({**self.base, **kw}, True)

    def test_full_and_outputting_on_ac_is_fully_charged(self):
        r = self.d(soc_pack=100, state="idle", watts_in=300, watts_out=250)
        self.assertEqual(r["state"], "full")

    def test_full_but_draining_is_battery_power(self):
        r = self.d(soc_pack=100, state="discharging", watts_out=300, dsg_remain_min=400)
        self.assertEqual(r["state"], "battery")

    def test_empty_discharging_is_dead(self):
        self.assertEqual(self.d(soc_pack=0.5, state="discharging")["state"], "dead")

    def test_idle_mid_charge(self):
        self.assertEqual(self.d()["state"], "idle")

    def test_unknown_remaining_time_is_a_dash_not_a_number(self):
        r = self.d(state="discharging", dsg_remain_min=None)
        self.assertEqual(r["time_label"], "—")


class FakeClient:
    def list_devices(self):
        return DEVICES

    def quota_all(self, sn):
        return json.loads((S / f"quota_{sn}.json").read_text())["data"]


class EndToEnd(unittest.TestCase):
    def test_poller_and_http(self):
        units = [{"sn": sn, "label": k, "role": "sound" if k.startswith("SND") else "video",
                  "set": k[-1], "enabled": True} for k, sn in SN.items()]
        units.append({"sn": "R351ZAB4HG591141", "label": "Comms", "enabled": False})
        p = Poller(FakeClient(), units, poll_seconds=1)
        p.poll_once()
        srv = make_server(p, "127.0.0.1", 0)
        port = srv.server_address[1]
        import threading
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            data = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status").read())
            html = urllib.request.urlopen(f"http://127.0.0.1:{port}/").read().decode()
        finally:
            srv.shutdown()
        self.assertEqual(len(data["units"]), 4)             # Comms excluded
        by = {u["label"]: u for u in data["units"]}
        self.assertEqual(by["VDO B"]["state"], "battery")
        self.assertEqual(by["SND A"]["state"], "offline")
        self.assertIsNone(by["SND A"]["age_s"])             # never seen live
        self.assertIsNotNone(by["SND B"]["age_s"])
        self.assertIn("Cart power", html)


class ManualRefresh(unittest.TestCase):
    def _units(self):
        return [{"sn": sn, "label": k, "role": "sound", "set": k[-1], "enabled": True}
                for k, sn in SN.items()]

    def test_refresh_polls_now_then_respects_cooldown(self):
        p = Poller(FakeClient(), self._units(), poll_seconds=60, min_refresh_gap=0.3)
        p.start()
        time.sleep(0.5)                       # first poll done; poller now sleeping
        before = p.poll_count
        self.assertTrue(p.request_refresh())  # wakes it and waits for the new poll
        self.assertGreater(p.poll_count, before)
        self.assertFalse(p.request_refresh()) # immediate second press: inside cooldown
        p.stop()

    def test_refresh_endpoint(self):
        import threading
        p = Poller(FakeClient(), self._units(), poll_seconds=60, min_refresh_gap=0.3)
        p.start()
        time.sleep(0.5)
        srv = make_server(p, "127.0.0.1", 0)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/refresh", method="POST")
            data = json.loads(urllib.request.urlopen(req).read())
        finally:
            srv.shutdown()
            p.stop()
        self.assertTrue(data["refreshed"])
        self.assertEqual(len(data["units"]), 4)


if __name__ == "__main__":
    unittest.main()
