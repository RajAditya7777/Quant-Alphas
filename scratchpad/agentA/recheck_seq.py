from common import *
import sys
from concurrent.futures import ThreadPoolExecutor
ids=sys.argv[1:]
def go(a):
    if bl.time_left_s()<900: return
    for att in range(3):
        try:
            s=bl.session(); m=prod_endpoint(s,a)
            sc=bl.corr_check(s,a,max_wait=300).get("SELF_CORRELATION",(None,None))
            bank(s,a,{"PROD_CORRELATION":("ENDPOINT_MAX",m),"SELF_CORRELATION":sc}); return
        except SystemExit: raise
        except Exception as e: print("ERR",a,e,flush=True); time.sleep(30)
with ThreadPoolExecutor(3) as ex: list(ex.map(go,ids))
print("ALLDONE")
