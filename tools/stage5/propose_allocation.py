#!/usr/bin/env python3
"""Generate an allocation proposal using identities/history only, never scores."""
import argparse
from pathlib import Path
from string_isonoise.stage5.handoff import read_handoff
from string_isonoise.stage5.allocation import historical_exposure, proposal
from string_isonoise.stage4.common import atomic, digest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--handoff', type=Path, required=True)
    p.add_argument('--results', type=Path, default=Path('results'))
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--additional-introclass-groups', type=int, default=0)
    p.add_argument('--additional-codeflaws-groups', type=int, default=0)
    p.add_argument('--seed', type=int)
    args = p.parse_args()
    if args.output.exists():
        p.error('Preserve the existing proposal; use a fresh output file')
    additional = {k:v for k,v in [('introclass',args.additional_introclass_groups),
                                  ('codeflaws',args.additional_codeflaws_groups)] if v}
    result = proposal(read_handoff(args.handoff), historical_exposure(args.results), digest(args.handoff),
                      additional_groups=additional, seed=args.seed)
    atomic(args.output, result)
    print(result['status'], result['counts'], result['by_benchmark'], 'groups:', result['group_count'])


if __name__ == '__main__':
    main()
