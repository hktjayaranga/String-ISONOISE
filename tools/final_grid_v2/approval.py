"""Record consent only. Never qualifies a host or creates execution authority."""
import argparse
from .consent import record

def main():
    p=argparse.ArgumentParser()
    for key in ('campaign','evidence','researcher'):p.add_argument('--'+key,required=True)
    a=p.parse_args();print(record(a.campaign,a.evidence,a.researcher))
if __name__=='__main__': main()
