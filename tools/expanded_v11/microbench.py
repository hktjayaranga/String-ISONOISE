"""Disposable repeated frozen-learner build, with reproducibility fingerprints."""
import argparse
import gc
import resource
import time
from collections import Counter
from contextlib import nullcontext
from .common import *
from .memory import proc_memory, reclaim_between_fits


def main():
    p = argparse.ArgumentParser()
    p.add_argument('request'); p.add_argument('output')
    p.add_argument('--fits', type=int, default=1000)
    p.add_argument('--managed', action='store_true')
    a = p.parse_args()
    worker_limits(180)
    from string_isonoise.grammar2fix.evidence_loader import load_evidence
    from string_isonoise.core.detection_oracle import build_detection_oracle
    settings = read(a.request)
    evidence = load_evidence(Path(settings['evidence']))
    output = Path(a.output); output.mkdir(parents=True, exist_ok=False)
    context = (reclaim_between_fits(record=lambda r: append(output/'collections.jsonl', r))
               if a.managed else nullcontext())
    started = time.monotonic(); signatures = []
    with context:
        for index in range(a.fits):
            model = build_detection_oracle(evidence.T, evidence.context)
            if index % 100 == 0:
                signatures.append(digest([x.value for x in model.predict_many(sorted(evidence.T))]))
                append(output/'memory.jsonl', dict(fit=index+1, elapsed=time.monotonic()-started, **proc_memory()))
    before = proc_memory(); collected = gc.collect(2); after = proc_memory()
    create(output/'result.json', dict(managed=a.managed, fits=a.fits, seconds=time.monotonic()-started,
           prediction_signatures=signatures, input_count=len(evidence.T), before_final_collection=before,
           after_final_collection=after, collected_at_end=collected, gc_thresholds=gc.get_threshold(),
           peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
           source_request=sha(a.request), scope='DISPOSABLE_NONFINAL_MICROBENCHMARK'))


if __name__ == '__main__': main()
