from common import *
import sys, json
from concurrent.futures import ThreadPoolExecutor
batch = json.load(open(sys.argv[1]))
s = bl.session()
if bl.time_left_s() < 900: raise SystemExit("deadline")
items = [(b["code"], bl.usa_settings(b.get("neut","INDUSTRY"), b.get("decay",8))) for b in batch]
res = multisim(s, items) if False else bl.multisim(s, items)
passed = []
for r in res:
    if not r["alpha_id"]:
        print("SIMERR", r["error"], "|", r["expr"][:90]); continue
    sm = bl.alpha_summary(s, r["alpha_id"])
    print("SIM", r["alpha_id"], sm["settings"]["neutralization"], sm["settings"]["decay"], sm["sharpe"], sm["fitness"], sm["turnover"], sm["ops"], sm["fails"], "PASS" if bl.is_pass(sm) else "fail", "|", sm["code"], flush=True)
    if bl.is_pass(sm): passed.append(r["alpha_id"])
def go(a):
    try: bank(bl.session(), a)
    except Exception as e: print("ERR", a, e)
with ThreadPoolExecutor(3) as ex: list(ex.map(go, passed))
print("DONE", len(res), "sims", len(passed), "passed")
