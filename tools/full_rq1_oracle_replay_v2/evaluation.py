"""Separate evaluator: dataset values/labels never enter the learning process."""
import argparse
from pathlib import Path
from .model import evaluate

def main():
    p=argparse.ArgumentParser()
    for k in ('dataset','graph','output'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--arity',type=int,required=True);p.add_argument('--allowed',required=True)
    a=p.parse_args()
    if a.graph.name!='complete_oracle.json':raise ValueError('Exact complete-oracle graph required')
    evaluate(a.dataset,a.output,a.graph.parent,a.allowed,a.arity)
if __name__=='__main__':main()
