"""Explicit stop of one recorded service generation only."""
import re
import subprocess
import sys
from .common import read, require, identity

def stop(path):
    r=read(path)
    require(re.fullmatch(r'string-isonoise-grid-[0-9]{8}T[0-9]{6}Z-[0-9]+\.service',r['service']) is not None, 'Wrong service')
    require(r['boot_id']==identity()['boot_id'] and bool(r['invocation_id']), 'Stale/unrecorded service generation')
    current=subprocess.check_output(['systemctl','--user','show',r['service'],'-p','InvocationID','--value'],text=True).strip()
    require(current==r['invocation_id'],'Service generation changed: do not signal')
    subprocess.run(['systemctl','--user','stop',r['service']],check=True)

if __name__=='__main__':stop(sys.argv[1])
