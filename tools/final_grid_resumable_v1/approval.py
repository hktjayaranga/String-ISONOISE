"""Records immutable researcher consent only; it never qualifies or launches a host."""
import argparse
from pathlib import Path
from tools.final_grid_v2.common import read,sha,require,utc
from tools.final_grid_v2.evidence_store import create
from .authorization import MODEL

def record(campaign,evidence,researcher):
    c=read(campaign);terms=read(c['consent_terms']);text=Path(evidence).read_text()
    from .authorization import validate_terms
    validate_terms(c)
    require(('CONSENT_TERMS_SHA256: '+sha(c['consent_terms'])) in Path(c['consent_request']).read_text(),'Request not bound to terms')
    require(sha(c['consent_request']) in text and sha(c['consent_terms']) in text,'Researcher evidence omits exact request or terms hash')
    require(researcher in text,'Researcher identity absent from evidence')
    require('I approve resumable execution policy' in text,'Explicit resumable consent wording absent')
    create(c['researcher_consent'],dict(model=MODEL,status='CONSENT_RECORDED_NOT_RUNTIME_AUTHORITY',researcher=researcher,utc=utc(),consent_request_sha256=sha(c['consent_request']),consent_terms_sha256=sha(c['consent_terms']),evidence_path=str(Path(evidence).resolve()),evidence_sha256=sha(evidence)))
def main():
 p=argparse.ArgumentParser();p.add_argument('--campaign',required=True);p.add_argument('--evidence',required=True);p.add_argument('--researcher',required=True);a=p.parse_args();record(a.campaign,a.evidence,a.researcher)
if __name__=='__main__':main()
