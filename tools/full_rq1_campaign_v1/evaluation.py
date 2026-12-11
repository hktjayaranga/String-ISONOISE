"""Held-out labels enter only this separate post-learning process."""
import argparse
from pathlib import Path
from .common import load,new_json,sha,require
from tools.full_rq1_stage_c3_v1.contract import input_identity
from tools.full_rq1_stage_c3_v1.verification import verify_graph,verify_predictions
from string_isonoise.grammar2fix.complete_oracle import CompleteOracle
from string_isonoise.grammar2fix.serialization import Serialization
from string_isonoise.models import Label


def evaluate(dataset,graph,output,arity,allowed):
    data=load(dataset);g=load(graph);verify_graph(g)
    oracle=CompleteOracle(g,Serialization(arity,allowed))
    rows=[{'input_sha256':input_identity(r['input']),
           'predicted_label':'PASS' if oracle(tuple(r['input'])) is Label.PASS else 'FAIL'} for r in data['validation']]
    metrics=verify_predictions(g,data['validation'],rows,allowed_characters=allowed)
    require(metrics['n']==len(data['validation']),'Intact validation denominator changed')
    Path(output).mkdir(exist_ok=False)
    new_json(Path(output)/'predictions.json',rows);new_json(Path(output)/'metrics.json',metrics)


def main():
    p=argparse.ArgumentParser();p.add_argument('--dataset',type=Path,required=True);p.add_argument('--graph',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--arity',type=int,required=True);p.add_argument('--allowed',required=True)
    a=p.parse_args();evaluate(a.dataset,a.graph,a.output,a.arity,a.allowed)
if __name__=='__main__':main()
