"""Read-only reconstruction; outputs confined to this final-selection workspace."""
import csv,gzip,hashlib,io,json,re,sys,zipfile
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from string_isonoise.grammar2fix.candidate_inventory import extract_candidates
from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject,c_test_files

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()
def save(name,x):
 with (OUT/name).open('x') as f:json.dump(x,f,indent=2,sort_keys=True);f.write('\n')
def key(s):return s['benchmark_family'],s['subject_identifier']
def main():
 preserved={str(p.relative_to(ROOT)):sha(p) for folder in ['assessments','data','results','docs','config','src','external','tools','tests'] for p in (ROOT/folder).rglob('*') if p.is_file() and OUT not in p.parents and '__pycache__' not in p.parts}
 save('preservation_before.json',preserved)
 orig=ROOT/'external/grammar2fix'; originalzip=Path('/home/thilina-jayaranga/Documents/grammar2fix.zip')
 stages={};archive_ids={};zipchecks=[]
 with zipfile.ZipFile(originalzip) as z:
  for p in orig.rglob('*'):
   if not p.is_file() or '__pycache__' in p.parts:continue
   rel=str(p.relative_to(orig));matches=[n for n in z.namelist() if n.endswith('/'+rel)]
   zipchecks.append(dict(path=rel,sha256=sha(p),zip_match=len(matches)==1 and z.read(matches[0])==p.read_bytes()))
 for stage in ['GI','BG','HSC','CCF','GE']:
  stages[stage]={}
  for family in ['introclass','codeflaws','quixbugs']:
   p=orig/f'results/{stage}/results_{family}.csv'; entries=extract_candidates(p.read_bytes(),family)
   stages[stage][family]=dict(path=str(p),sha256=sha(p),identities=entries)
   for e in entries:
    if family=='codeflaws' and not re.fullmatch(r'\d+-[A-Z0-9]+-bug-\d+-\d+',e['subject_id']):continue
    fam='IntroClass '+e['assignment'].capitalize() if family=='introclass' else ('Codeflaws' if family=='codeflaws' else 'QuixBugs')
    archive_ids.setdefault((fam,e['subject_id']),[]).append(dict(stage=stage,path=str(p),sha256=sha(p)))
 rda=[]
 for p in sorted((orig/'results').glob('*.Rda*')):
  b=gzip.decompress(p.read_bytes()); ss=[s.decode() for s in re.findall(rb'[ -~]{5,}',b)]
  rda.append(dict(path=str(p),sha256=sha(p),format=b[:7].hex(),codeflaws_identity_strings=[s for s in ss if re.fullmatch(r'\d+-[A-Z0-9]+-bug-\d+-\d+',s)],limitation='String extraction only, not row reconstruction; factors/version associations not inferred.'))
 save('original_records.json',dict(zip_sha256=sha(originalzip),zip_file_comparisons=zipchecks,stages=stages,rda=rda,exact_329_membership_recovered=False,original_paper_membership_verified=0,artifact_identity_vs_paper_membership='All record occurrences retained; matching aggregate family counts alone does not certify exact publication membership.'))
 old=json.loads((ROOT/'assessments/grammar2fix-feasibility-v1-20261103/candidate_identity_inventory.json').read_text()); mapping={key(s):s for s in old}
 intro=Path('/home/thilina-jayaranga/Documents/IntroClass');code=Path('/home/thilina-jayaranga/Documents/codeflaws')
 # All available versions of both string assignments, including absent GI IDs.
 extra=set(archive_ids)
 for assignment in ['checksum','syllables']:
  for p in (intro/assignment).glob('*/*/'+assignment+'.c'):extra.add(('IntroClass '+assignment.capitalize(),str(p.parent.relative_to(intro))))
 # Reapply original shell filters over the entire available Codeflaws archive.
 metadata=(code/'codeflaws-defect-detail-info.txt').read_text();wrong={l.split()[0] for l in metadata.splitlines() if 'WRONG_ANSWER' in l}
 shell=[]
 for p in sorted(code.iterdir()):
  if not p.is_dir() or p.name not in wrong:continue
  tests=sorted(p.glob('*input*')); blobs=[t.read_bytes() for t in tests if t.is_file()]
  okay=bool(blobs) and all(b.count(b'\n')<=1 for b in blobs) and any(re.fullmatch(rb'[a-zA-Z]*',l) for b in blobs for l in b.splitlines())
  shell.append(dict(subject_identifier=p.name,wrong_answer=True,shell_eligible=okay,input_count=len(blobs)))
  if okay:extra.add(('Codeflaws',p.name))
 save('archive_discovery.json',dict(codeflaws_shell_candidates=shell,introclass_source_versions={a:len(list((intro/a).glob('*/*/'+a+'.c'))) for a in ['checksum','syllables']},scope='Union of all original-stage IDs, complete original-shell Codeflaws discovery, all archived Checksum/Syllables versions, and the four string-only QuixBugs subjects. Other QuixBugs structured/list/numeric APIs are outside string-only scope.'))
 rows=[]
 for fam,sid in sorted(extra):
  s=dict(mapping.get((fam,sid),{}));s.update(benchmark_family=fam,subject_identifier=sid,original_paper_provenance_category='B',original_paper_membership='UNVERIFIED',original_experiment_records=archive_ids.get((fam,sid),[]))
  if not s['original_experiment_records']:s['original_paper_provenance_category']='C'
  try:
   if fam!='QuixBugs':
    spec=resolve_c_subject('Codeflaws' if fam=='Codeflaws' else 'IntroClass',code if fam=='Codeflaws' else intro,sid,require_binaries=False)
    files=c_test_files(spec); s.update(buggy_program_path=str(spec.buggy_source),golden_program_path=str(spec.golden_source),buggy_sha256=sha(spec.buggy_source),golden_sha256=sha(spec.golden_source),original_test_suite_path=str(spec.subject_dir) if hasattr(spec,'subject_dir') else str(spec.buggy_source.parent),original_test_case_count=len(files),original_suite_files=[dict(input_path=str(a),input_sha256=sha(a),expected_path=str(b),expected_sha256=sha(b)) for a,b in files])
    s['original_suite_files_sha256']=digest(s['original_suite_files'])
   else:
    s['original_suite_files']=[dict(path=s['original_test_suite_path'],sha256=sha(s['original_test_suite_path']))];s['original_suite_files_sha256']=digest(s['original_suite_files'])
   s['source_hashes_match_prior']=all(s[k]==mapping[(fam,sid)][k] for k in ['buggy_sha256','golden_sha256']) if (fam,sid) in mapping else None
   s['configuration_sha256']=digest([s['buggy_sha256'],s['golden_sha256'],s.get('original_test_suite_sha256',s['original_suite_files_sha256'])])
   s['discovery_status']='SOURCE_AND_SUITE_IDENTIFIED'
  except Exception as e:s.update(discovery_status='UNRESOLVED_MISSING_OR_INVALID_ARCHIVE',discovery_error=str(e))
  rows.append(s)
 save('candidate_inventory.json',dict(candidate_count=len(rows),family_counts=dict(Counter(s['benchmark_family'] for s in rows)),subjects=rows))
 print(json.dumps(dict(candidates=len(rows),family_counts=dict(Counter(s['benchmark_family'] for s in rows)),prior_files_preserved=len(preserved),zip_matches=sum(r['zip_match'] for r in zipchecks),zip_comparisons=len(zipchecks))))
if __name__=='__main__':main()
