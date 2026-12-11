"""Record V3 consent only; it cannot qualify or start a host."""
import argparse
from .consent import record

def main():
    parser = argparse.ArgumentParser()
    for key in ('campaign', 'evidence', 'researcher'): parser.add_argument('--' + key, required=True)
    args = parser.parse_args(); print(record(args.campaign, args.evidence, args.researcher))

if __name__ == '__main__': main()
