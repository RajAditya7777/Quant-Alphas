"""Usage: python3 submit_aqp.py <alpha_id> "<idea>" "<data rationale>" "<operator rationale>"
PATCH tags AQP202612 + 3-line description, then submit, poll, and verify OS/ACTIVE."""
import sys, json, time
import brain_lib as L

aid, idea, data_r, ops_r = sys.argv[1:5]
s = L.session()
desc = f"Idea: {idea}\nRationale for data used: {data_r}\nRationale for operators used: {ops_r}"
assert len(desc) >= 100, "description too short"

# 1. Pre-submit correlation gate
chk = L.corr_check(s, aid, max_wait=600)
print("check:", chk)
pc = chk.get("PROD_CORRELATION", ("?", None))
sc = chk.get("SELF_CORRELATION", ("?", None))
if not (pc[1] is not None and pc[1] < 0.60 and sc[1] is not None and sc[1] < 0.70):
    sys.exit(f"ABORT: correlation gate not met PROD={pc} SELF={sc}")

# 2. PATCH tag + description (no category field)
r = s.patch(f"{L.B}/alphas/{aid}", data=json.dumps({"tags": ["AQP202612"], "regular": {"description": desc}}))
print("PATCH", r.status_code, r.text[:200])
if r.status_code != 200:
    sys.exit("ABORT: PATCH failed")
a = s.get(f"{L.B}/alphas/{aid}").json()
assert "AQP202612" in (a.get("tags") or []), "tag not set"

# 3. Submit and poll
r = s.post(f"{L.B}/alphas/{aid}/submit")
print("SUBMIT", r.status_code, r.text[:200])
for _ in range(120):
    r = s.get(f"{L.B}/alphas/{aid}/submit")
    if r.status_code == 200 and r.text.strip():
        ch = r.json().get("is", {}).get("checks", [])
        fails = [c for c in ch if c["result"] == "FAIL"]
        if fails:
            sys.exit(f"SUBMIT FAILED: {fails}")
        if not any(c["result"] == "PENDING" for c in ch):
            break
    elif r.status_code not in (200, 404):
        print("poll", r.status_code, r.text[:200])
    time.sleep(float(r.headers.get("Retry-After", 5)) or 5)

a = s.get(f"{L.B}/alphas/{aid}").json()
print("FINAL", aid, "stage", a["stage"], "status", a["status"], "tags", a.get("tags"),
      "cls", [c["id"] for c in a.get("classifications") or []])
