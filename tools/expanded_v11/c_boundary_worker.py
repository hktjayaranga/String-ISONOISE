"""Isolated disposable upstream worker with an explicit trusted-input boundary."""
import sys
from .common import *
from .source_boundary import guarded_class


def main(path):
    settings=read(path)
    output=Path(settings['output']).resolve()
    if not output.is_relative_to(OUT/'label_generation'):
        raise ValueError('Only V11 disposable domain-generation controls are authorized')
    import string_isonoise.grammar2fix.c_baseline_worker as original
    old=original.CProgramTrustedOracle
    original.CProgramTrustedOracle=guarded_class(old,lambda row:append(output/'source_domain_rejections.jsonl',row))
    try:original.run(settings)
    finally:original.CProgramTrustedOracle=old


if __name__=='__main__':main(sys.argv[1])
