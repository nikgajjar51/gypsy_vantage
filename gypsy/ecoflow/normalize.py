"""
Normalize a raw EcoFlow DELTA 2 Max "quota/all" snapshot into clean metrics.

Design rules (learned from the real dumps):
  * The snapshot has NO timestamp. "Freshness" must come from the collector
    (online flag + when we last received a live update), never from this data.
  * Sentinel values are not real readings: remain-time 5999 means "n/a",
    capacity 4294967295 means "n/a". They become None.
  * Some fields come back empty even when a unit is online (cell arrays on
    two of five units). Empty/missing -> None, never 0.
  * Charge/discharge state is derived from the sign of pack current, which is
    unambiguous, instead of EcoFlow's state codes, which I haven't verified.
  * Units: voltages/currents arrive as mV/mA; converted to V/A here.
"""

REMAIN_NA = 5999          # minutes; EcoFlow's "not applicable / >99h" marker
IDLE_DEADBAND_A = 0.5     # |pack current| below this counts as idle


def _get(q, key):
    return q.get(key)


def _mv(v):
    return None if v is None else round(v / 1000.0, 3)


def _remain(v):
    return None if v is None or v >= REMAIN_NA else int(v)


def _minmax(arr):
    return (min(arr), max(arr)) if arr else (None, None)


def normalize(q: dict) -> dict:
    """q is the 'data' object of a quota/all response."""
    amp_a = _mv(_get(q, "bms_bmsStatus.amp"))
    if amp_a is None:
        state = None
    elif amp_a > IDLE_DEADBAND_A:
        state = "charging"
    elif amp_a < -IDLE_DEADBAND_A:
        state = "discharging"
    else:
        state = "idle"

    cell_v = _get(q, "bms_bmsStatus.cellVol") or []
    cell_t = _get(q, "bms_bmsStatus.cellTemp") or []
    cv_min, cv_max = _minmax(cell_v)

    # Error codes: keep every one we've seen; non-zero anywhere is worth a look.
    errs = {
        "bms_err": _get(q, "bms_bmsStatus.errCode"),
        "bms_all_err": _get(q, "bms_bmsStatus.allErrCode"),
        "bms_fault": _get(q, "bms_bmsStatus.bmsFault"),
        "inv_err": _get(q, "inv.errCode"),
        "pd_err": _get(q, "pd.errCode"),
        "mppt_fault": _get(q, "mppt.faultCode"),
    }

    return {
        # --- charge level (three fields disagree at times; keep all three) ---
        "soc_display": _get(q, "bms_emsStatus.f32LcdShowSoc"),  # LCD value
        "soc_pack": _get(q, "bms_bmsStatus.f32ShowSoc"),        # BMS value
        "soc_pd": _get(q, "pd.soc"),                            # PD value
        # --- power ---
        "watts_in": _get(q, "pd.wattsInSum"),
        "watts_out": _get(q, "pd.wattsOutSum"),
        "ac_in_w": _get(q, "inv.inputWatts"),
        "ac_out_w": _get(q, "inv.outputWatts"),
        "state": state,
        "remain_min": _remain(_get(q, "pd.remainTime")),
        # EMS remaining times matched the physics on every unit we checked
        # (pd.remainTime did not, e.g. showed 1 min on an 86% unit).
        "dsg_remain_min": _remain(_get(q, "bms_emsStatus.dsgRemainTime")),
        "chg_remain_min": _remain(_get(q, "bms_emsStatus.chgRemainTime")),
        # --- battery electrical ---
        "pack_v": _mv(_get(q, "bms_bmsStatus.vol")),
        "pack_a": amp_a,
        "cell_v_min": _mv(cv_min if cv_min is not None
                          else _get(q, "bms_bmsStatus.minCellVol")),
        "cell_v_max": _mv(cv_max if cv_max is not None
                          else _get(q, "bms_bmsStatus.maxCellVol")),
        "cell_spread_mv": _get(q, "bms_bmsStatus.maxVolDiff"),
        # --- temperatures (degC) ---
        "temp_batt": _get(q, "bms_bmsStatus.temp"),
        "temp_cell_max": _get(q, "bms_bmsStatus.maxCellTemp"),
        "temp_inv_out": _get(q, "inv.outTemp"),
        "temp_inv_dcin": _get(q, "inv.dcInTemp"),
        # --- health / lifetime ---
        "soh": _get(q, "bms_bmsStatus.soh"),
        "cycles": _get(q, "bms_bmsStatus.cycles"),
        "full_cap_mah": _get(q, "bms_bmsStatus.fullCap"),
        "design_cap_mah": _get(q, "bms_bmsStatus.designCap"),
        "ac_in_v": _mv(_get(q, "inv.acInVol")),
        # --- faults ---
        "errors": errs,
        "has_error": any(v not in (0, None) for v in errs.values()),
        # --- data-quality flags ---
        "cells_reported": bool(cell_v),
    }
