"""Shared BRAIN helpers for the parallel AQP agents.

Each agent process must use ONLY ONE Multi-Sim slot at a time (3 agents x 1 = BRAIN's cap of 3).
"""
import json, time, requests
from datetime import datetime, timezone

B = "https://api.worldquantbrain.com"
TOKEN_FILE = "/Users/flexer/Downloads/BRAIN_Expert_Kit_For_Friend/brain_token.txt"
TOKEN_EXP_UTC = 1796518685  # JWT exp claim (fresh token); stop ~15 min before


def session():
    t = open(TOKEN_FILE).read().strip()
    s = requests.Session()
    s.headers.update({
        "Authorization": f"Bearer {t}", "Cookie": f"t={t}",
        "Origin": "https://platform.worldquantbrain.com",
        "Referer": "https://platform.worldquantbrain.com/",
        "Content-Type": "application/json",
    })
    return s


def time_left_s():
    return TOKEN_EXP_UTC - time.time()


def usa_settings(neut="INDUSTRY", decay=8, trunc=0.08):
    return {"instrumentType": "EQUITY", "region": "USA", "universe": "TOP3000", "delay": 1,
            "decay": decay, "neutralization": neut, "truncation": trunc, "pasteurization": "ON",
            "unitHandling": "VERIFY", "nanHandling": "ON", "language": "FASTEXPR", "visualization": False}


def _req(s, method, url, **kw):
    for attempt in range(12):
        r = s.request(method, url, timeout=60, **kw)
        if r.status_code == 401:
            raise SystemExit("401: token expired - stop and ask user for a fresh token")
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(min(60, float(r.headers.get("Retry-After", 5 * (attempt + 1)))))
            continue
        return r
    return r


def multisim(s, items):
    """items: list of (expr, settings) up to 10. Blocks until done. Returns list of dicts
    {expr, settings, alpha_id or None, error}. Uses exactly one concurrent Multi-Sim slot."""
    payload = [{"type": "REGULAR", "settings": st, "regular": ex} for ex, st in items[:10]]
    while True:
        r = _req(s, "POST", f"{B}/simulations", data=json.dumps(payload))
        if r.status_code == 201:
            break
        if "CONCURRENT" in r.text.upper() or r.status_code == 429:
            time.sleep(20); continue
        return [{"expr": ex, "settings": st, "alpha_id": None, "error": f"POST {r.status_code} {r.text[:200]}"} for ex, st in items]
    loc = r.headers["Location"]
    while True:
        r = _req(s, "GET", loc)
        d = r.json() if r.text.strip() else {}
        if d.get("status") in ("COMPLETE", "ERROR", "FAIL", "WARNING") and d.get("children"):
            break
        if d.get("status") in ("ERROR", "FAIL") and not d.get("children"):
            return [{"expr": ex, "settings": st, "alpha_id": None, "error": str(d)[:200]} for ex, st in items]
        time.sleep(float(r.headers.get("Retry-After", 5)) or 5)
    out = []
    for cid, (ex, st) in zip(d["children"], items):
        c = _req(s, "GET", f"{B}/simulations/{cid}").json()
        out.append({"expr": ex, "settings": st, "alpha_id": c.get("alpha"),
                    "error": None if c.get("alpha") else str(c.get("message") or c.get("status"))[:200]})
    return out


def alpha_summary(s, aid):
    a = _req(s, "GET", f"{B}/alphas/{aid}").json()
    i = a["is"]
    fails = [c["name"] for c in i.get("checks", []) if c["result"] == "FAIL"]
    return {"id": aid, "sharpe": i.get("sharpe"), "fitness": i.get("fitness"), "turnover": i.get("turnover"),
            "ops": a["regular"].get("operatorCount"), "fails": fails, "code": a["regular"]["code"],
            "settings": a["settings"]}


def is_pass(sm):
    return (not sm["fails"] and (sm["ops"] or 99) <= 8 and (sm["sharpe"] or 0) >= 1.25
            and (sm["fitness"] or 0) >= 1.0)


def corr_check(s, aid, max_wait=600):
    """GET /alphas/{id}/check until PROD/SELF correlation resolve. Returns dict name->(result,value)."""
    t0 = time.time()
    while time.time() - t0 < max_wait:
        r = _req(s, "GET", f"{B}/alphas/{aid}/check")
        if r.status_code == 200 and r.text.strip():
            ch = r.json().get("is", {}).get("checks", [])
            res = {c["name"]: (c["result"], c.get("value")) for c in ch}
            p = res.get("PROD_CORRELATION", ("PENDING",))[0]
            sc = res.get("SELF_CORRELATION", ("PENDING",))[0]
            if ch and p != "PENDING" and sc != "PENDING":
                return {k: v for k, v in res.items() if k in ("PROD_CORRELATION", "SELF_CORRELATION", "REGULAR_SUBMISSION")}
        time.sleep(float(r.headers.get("Retry-After", 5)) or 5)
    return {"PROD_CORRELATION": ("TIMEOUT", None)}


def datafields(s, dataset_id, limit=50):
    r = _req(s, "GET", f"{B}/data-fields", params={"dataset.id": dataset_id, "instrumentType": "EQUITY",
             "region": "USA", "delay": 1, "universe": "TOP3000", "limit": limit})
    return r.json().get("results", [])


def datasets(s, limit=50, offset=0):
    r = _req(s, "GET", f"{B}/data-sets", params={"instrumentType": "EQUITY", "region": "USA", "delay": 1,
             "universe": "TOP3000", "limit": limit, "offset": offset})
    return r.json()


def bank_append(path, rec):
    try:
        bank = json.load(open(path))
    except Exception:
        bank = []
    bank.append(rec)
    json.dump(bank, open(path, "w"), indent=1)
