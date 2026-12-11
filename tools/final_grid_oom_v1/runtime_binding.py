"""Strict amended qualification check, then the unchanged official V2 binder."""
import argparse
from tools.final_grid_v2.common import read
from tools.final_grid_v2.consent import validate_consent
from tools.final_grid_v2.runtime_binding import bind as official_bind
from .verify import verify

def bind(campaign,qualification,output):
    c=read(campaign);validate_consent(c);verify(c,qualification)
    return official_bind(campaign,qualification,output)

def main():
    p=argparse.ArgumentParser()
    for n in ('campaign','qualification','output'):p.add_argument('--'+n,required=True)
    a=p.parse_args();print(bind(a.campaign,a.qualification,a.output))
if __name__=='__main__':main()
