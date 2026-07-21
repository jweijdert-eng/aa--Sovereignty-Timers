"""Data-laag — Sovereignty Structures Timer.

Alles komt uit **publieke** ESI-endpoints (geen token, geen scopes):

    /sovereignty/structures/   alle IHUB/TCU met ADM + kwetsbaarheidsvenster
    /sovereignty/campaigns/    actieve aanvallen (command nodes) met scores
    /universe/regions|constellations|systems   om tot de systemen van één regio
                               te komen en namen/security te vinden

We filteren op één regio (default Cobalt Edge). Statische data (regio→systemen,
namen) wordt lang gecached; de sov-status kort.
"""

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import requests

from django.core.cache import cache

logger = logging.getLogger(__name__)

ESI = "https://esi.evetech.net/latest"
UA = {"User-Agent": "dutchlegions-auth (sovereignty-timer)"}

STATIC_TTL = 30 * 86400   # regio-systemen + namen veranderen (vrijwel) nooit
SOV_TTL = 300             # sov-status: 5 minuten

TYPE_NAMES = {32458: "IHUB", 32226: "TCU"}
TYPE_FULL = {32458: "Infrastructure Hub", 32226: "Territorial Claim Unit"}

EVENT_NL = {
    "ihub_defense": "IHUB-aanval",
    "tcu_defense": "TCU-aanval",
    "station_defense": "Station-aanval",
    "station_freeport": "Freeport",
}


def _get(url, timeout=15):
    try:
        r = requests.get(url, headers=UA, timeout=timeout)
        if r.ok:
            return r.json()
        logger.warning("SovTimer: %s gaf status %s", url, r.status_code)
    except Exception as e:  # noqa: BLE001
        logger.warning("SovTimer: fetch faalde %s: %s", url, e)
    return None


def _parallel(jobs, max_workers=20):
    if not jobs:
        return {}
    with ThreadPoolExecutor(max_workers=min(max_workers, len(jobs))) as ex:
        futs = {k: ex.submit(fn) for k, fn in jobs.items()}
        return {k: f.result() for k, f in futs.items()}


def _parse(s):
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (ValueError, AttributeError):
        return None


def _names(ids):
    """id → naam (alliance/corp/…) via bulk-POST /universe/names, met cache."""
    ids = list({int(i) for i in ids if i})
    out, missing = {}, []
    for i in ids:
        c = cache.get(f"sov_name_{i}")
        if c is not None:
            out[i] = c
        else:
            missing.append(i)
    for i in range(0, len(missing), 1000):
        chunk = missing[i:i + 1000]
        try:
            r = requests.post(f"{ESI}/universe/names/?datasource=tranquility",
                              json=chunk, headers=UA, timeout=12)
            if r.ok:
                for x in r.json():
                    out[x["id"]] = x["name"]
                    cache.set(f"sov_name_{x['id']}", x["name"], STATIC_TTL)
        except Exception:  # noqa: BLE001
            pass
    return out


def region_map(region_id):
    """{"name", "systems": {system_id: {"name", "sec"}}} voor een regio.

    Regio → constellations → systemen; per systeem naam + security. Lang gecached.
    """
    key = f"sov_regionmap_{region_id}"
    cached = cache.get(key)
    if cached is not None:
        return cached

    reg = _get(f"{ESI}/universe/regions/{region_id}/?datasource=tranquility")
    if not isinstance(reg, dict):
        return {"name": f"#{region_id}", "systems": {}}

    cons = reg.get("constellations") or []
    con_data = _parallel({c: (lambda c=c: _get(f"{ESI}/universe/constellations/{c}/?datasource=tranquility"))
                          for c in cons})
    system_ids = []
    for c in con_data.values():
        if isinstance(c, dict):
            system_ids.extend(c.get("systems") or [])

    sys_data = _parallel({s: (lambda s=s: _get(f"{ESI}/universe/systems/{s}/?datasource=tranquility"))
                          for s in system_ids})
    systems = {}
    for sid, d in sys_data.items():
        if isinstance(d, dict):
            systems[sid] = {"name": d.get("name", f"#{sid}"),
                            "sec": round(float(d.get("security_status") or 0), 1)}

    out = {"name": reg.get("name", f"#{region_id}"), "systems": systems}
    cache.set(key, out, STATIC_TTL)
    return out


def _fmt_delta(dt, now):
    """Compacte 'over 3u 12m' / 'nu' / 'voorbij'."""
    if not dt:
        return "—"
    secs = (dt - now).total_seconds()
    if -60 <= secs <= 0:
        return "nu"
    if secs < 0:
        return "voorbij"
    d = int(secs // 86400)
    h = int((secs % 86400) // 3600)
    m = int((secs % 3600) // 60)
    if d:
        return f"{d}d {h}u"
    if h:
        return f"{h}u {m}m"
    return f"{m}m"


SCORE_BASELINE = 1800   # basislijn ~30 min vasthouden, zodat de ⚡ lang zichtbaar blijft


def _score_beweging(region_id, rows, now_ts):
    """Vergelijk campaign-scores met de vorige snapshot en markeer beweging.

    Vult per campaign-rij d_def/d_att/moved/trend. De basislijn wordt pas
    ververst als 'ie ouder is dan SCORE_BASELINE, zodat een verschuiving een paar
    minuten zichtbaar blijft (ook bij handmatig verversen).
    """
    key = f"sov_scores_{region_id}"
    prev = cache.get(key) or {}
    new_snap = {}
    for r in rows:
        if r["status"] != "campaign":
            continue
        sid = r["structure_id"]
        p = prev.get(sid)
        if p:
            r["d_def"] = r["defender_score"] - p["def"]
            r["d_att"] = r["attackers_score"] - p["att"]
            r["moved"] = (r["d_def"] != 0 or r["d_att"] != 0)
            r["trend"] = "att" if r["d_att"] > 0 else ("def" if r["d_def"] > 0 else "")
        # Basislijn behouden zolang 'ie jong is; anders verversen naar nu.
        if p and (now_ts - p.get("ts", 0)) < SCORE_BASELINE:
            new_snap[sid] = p
        else:
            new_snap[sid] = {"def": r["defender_score"], "att": r["attackers_score"], "ts": now_ts}
    cache.set(key, new_snap, STATIC_TTL)


def timers(region_id, force=False):
    """Sov-structuren in de regio met kwetsbaarheid/aanval, sorteerklaar.

    → {"region", "rows": [...], "bijgewerkt", "aantal", "kwetsbaar_nu"}
    """
    key = f"sov_timers_{region_id}"
    if not force:
        cached = cache.get(key)
        if cached is not None:
            return cached

    rmap = region_map(region_id)
    sys_ids = set(rmap["systems"].keys())
    now = datetime.now(timezone.utc)

    structures = _get(f"{ESI}/sovereignty/structures/?datasource=tranquility") or []
    campaigns = _get(f"{ESI}/sovereignty/campaigns/?datasource=tranquility") or []

    # Actieve aanvallen op struct-id, voor de regio.
    camp_by_struct = {}
    for c in campaigns:
        if c.get("solar_system_id") in sys_ids and c.get("structure_id"):
            camp_by_struct[c["structure_id"]] = c

    mine = [s for s in structures if s.get("solar_system_id") in sys_ids]

    # Namen (eigenaars + verdedigers) in bulk.
    ally_ids = {s.get("alliance_id") for s in mine if s.get("alliance_id")}
    ally_ids |= {c.get("defender_id") for c in camp_by_struct.values() if c.get("defender_id")}
    names = _names(ally_ids)

    rows = []
    for s in mine:
        sid = s.get("solar_system_id")
        sysinfo = rmap["systems"].get(sid, {"name": f"#{sid}", "sec": 0})
        start = _parse(s.get("vulnerable_start_time"))
        end = _parse(s.get("vulnerable_end_time"))
        # Als het venster voorbij is, toon het eerstvolgende (zelfde tijd, +1 dag).
        while end and end < now:
            start = (start + timedelta(days=1)) if start else None
            end = end + timedelta(days=1)

        camp = camp_by_struct.get(s.get("structure_id"))
        if camp:
            status = "campaign"
            when = _parse(camp.get("start_time")) or start
        elif start and end and start <= now <= end:
            status = "vulnerable"
            when = end            # tot wanneer nog kwetsbaar
        else:
            status = "upcoming"
            when = start

        tid = s.get("structure_type_id")
        rows.append({
            "structure_id": s.get("structure_id"),
            "type_id": tid,
            "type": TYPE_NAMES.get(tid, str(tid)),
            "type_full": TYPE_FULL.get(tid, str(tid)),
            "system_id": sid,
            "system": sysinfo["name"],
            "sec": sysinfo["sec"],
            "alliance_id": s.get("alliance_id"),
            "alliance": names.get(s.get("alliance_id"), "—"),
            "adm": s.get("vulnerability_occupancy_level"),
            "vuln_start": start,
            "vuln_end": end,
            "status": status,
            "when": when,
            "when_fmt": _fmt_delta(when, now),
            "campaign": bool(camp),
            "defender_id": camp.get("defender_id") if camp else None,
            "defender": names.get(camp.get("defender_id"), "—") if camp else "",
            "defender_score": round(camp.get("defender_score", 0) * 100) if camp else None,
            "attackers_score": round(camp.get("attackers_score", 0) * 100) if camp else None,
            # Score-beweging (proxy voor "iemand linkt de node") — hieronder gevuld.
            "moved": False, "d_def": 0, "d_att": 0, "trend": "",
        })

    # Sorteren: aanval eerst, dan kwetsbaar-nu, dan op eerstvolgend venster.
    rank = {"campaign": 0, "vulnerable": 1, "upcoming": 2}
    far = now + timedelta(days=99)
    rows.sort(key=lambda r: (rank.get(r["status"], 3), r["when"] or far))

    # Score-beweging: vergelijk de campaign-scores met een bewaarde snapshot. Als de
    # score sinds de basislijn is verschoven, wordt de node actief gelinkt (entosis).
    _score_beweging(region_id, rows, now.timestamp())

    out = {
        "region": rmap["name"],
        "region_id": region_id,
        "rows": rows,
        "aantal": len(rows),
        "kwetsbaar_nu": sum(1 for r in rows if r["status"] in ("vulnerable", "campaign")),
        "onder_aanval": sum(1 for r in rows if r["status"] == "campaign"),
        "bijgewerkt": now.isoformat(),
    }
    cache.set(key, out, SOV_TTL)
    return out
