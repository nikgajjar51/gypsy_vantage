"""
Turn normalized metrics + the cloud's online flag into what the dashboard shows.

States (key -> label):
  offline   Offline          not connected to EcoFlow's cloud (WiFi off / out of range / powered off)
  charging  Charging         battery taking charge
  full      Fully charged    at ~100% and not discharging (includes running a load from AC)
  battery   Battery power    discharging; time label = time until empty
  idle      Idle             not charging, not discharging, not full
  dead      Dead             online but empty (<= DEAD_AT %)
Offline is never treated as "broken": it only means "not reporting".
"""
FULL_AT = 99.5
DEAD_AT = 1.0


def fmt_minutes(m):
    if m is None:
        return None
    h, mm = divmod(int(m), 60)
    return f"{h}h {mm:02d}m" if h else f"{mm} min"


def derive(n, online, soc_source="pack"):
    """n = normalize(...) output (or None if we never got a snapshot)."""
    out = {"state": "offline", "state_label": "Offline", "soc": None,
           "time_label": None, "time_sub": None,
           "watts_in": None, "watts_out": None, "soc_is_last_known": False}
    if n is None:
        return out

    soc = n.get(f"soc_{soc_source}")
    if soc is None:  # fall back to any charge value we have
        soc = next((n[k] for k in ("soc_pack", "soc_display", "soc_pd")
                    if n.get(k) is not None), None)
    out["soc"] = soc

    if not online:
        out["soc_is_last_known"] = True
        return out  # offline: no live watts, no time estimates

    out["watts_in"], out["watts_out"] = n.get("watts_in"), n.get("watts_out")
    s = n.get("state")
    full = soc is not None and soc >= FULL_AT

    if full and s != "discharging":
        out.update(state="full", state_label="Fully charged", time_label="Fully charged")
    elif s == "charging":
        out.update(state="charging", state_label="Charging", time_label="Charging")
        t = fmt_minutes(n.get("chg_remain_min"))
        out["time_sub"] = f"{t} to full" if t else None
    elif s == "discharging":
        if soc is not None and soc <= DEAD_AT:
            out.update(state="dead", state_label="Dead", time_label="Dead")
        else:
            t = fmt_minutes(n.get("dsg_remain_min"))
            out.update(state="battery", state_label="Battery power", time_label=t or "—")
    else:
        out.update(state="idle", state_label="Idle", time_label="—")
    return out
