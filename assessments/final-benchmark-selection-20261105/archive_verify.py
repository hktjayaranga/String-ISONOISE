import hashlib,json,subprocess,tarfile
from pathlib import Path
OUT=Path(__file__).resolve().parent

def read(p):return json.loads(Path(p).read_text())
def filehash(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def main():
 candidates=read(OUT/'candidate_inventory.json')['subjects'];wanted={};selected={(s['benchmark_family'],s['subject_identifier']) for s in read(OUT/'selected_subject_manifest.json')['subjects']}
 for s in candidates:
  if s['benchmark_family']!='Codeflaws':continue
  for role in ['buggy','golden']:
   p=Path(s[role+'_program_path']);wanted['codeflaws/'+s['subject_identifier']+'/'+p.name]=dict(expected_sha256=s[role+'_sha256'],kind=role,subject=s['subject_identifier'],selected=('Codeflaws',s['subject_identifier']) in selected)
  for row in s['original_suite_files']:
   for field,hashfield in [('input_path','input_sha256'),('expected_path','expected_sha256')]:
    p=Path(row[field]);wanted['codeflaws/'+s['subject_identifier']+'/'+p.name]=dict(expected_sha256=row[hashfield],kind=field,subject=s['subject_identifier'],selected=('Codeflaws',s['subject_identifier']) in selected)
 archive=Path('/home/thilina-jayaranga/Documents/codeflaws.tar.gz');matches=[];mismatches=[]
 with tarfile.open(archive,'r|gz') as t:
  for m in t:
   if m.name not in wanted or not m.isfile():continue
   b=t.extractfile(m).read();r=wanted.pop(m.name);actual=hashlib.sha256(b).hexdigest();rec=dict(member=m.name,actual_sha256=actual,**r)
   (matches if actual==r['expected_sha256'] else mismatches).append(rec)
 git=[]
 for family,repo in [('IntroClass',Path('/home/thilina-jayaranga/Documents/IntroClass')),('QuixBugs',Path('/home/thilina-jayaranga/Documents/QuixBugs'))]:
  proc=subprocess.run(['git','-C',str(repo),'ls-files','-s'],capture_output=True,text=True,check=True);tracked={line.split('\t',1)[1]:line.split()[1] for line in proc.stdout.splitlines() if '\t' in line};head=subprocess.run(['git','-C',str(repo),'rev-parse','HEAD'],capture_output=True,text=True,check=True).stdout.strip()
  for s in candidates:
   if not s['benchmark_family'].startswith(family):continue
   paths=[s['buggy_program_path'],s['golden_program_path']]
   if family=='IntroClass':paths.extend(v[k] for v in s['original_suite_files'] for k in ['input_path','expected_path'])
   else:paths.append(s['original_test_suite_path'])
   for p in dict.fromkeys(paths):
    path=Path(p);rel=str(path.relative_to(repo));b=path.read_bytes();blob=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest();git.append(dict(family=family,subject=s['subject_identifier'],path=str(path),head=head,expected_git_blob=tracked.get(rel),actual_git_blob=blob,sha256=hashlib.sha256(b).hexdigest(),matches_tracked_blob=tracked.get(rel)==blob))
 report=dict(status='PASS' if not mismatches and not wanted and all(r['matches_tracked_blob'] for r in git) else 'QUALIFIED',codeflaws_archive=str(archive),archive_sha256=filehash(archive),matched_archive_files=len(matches),matched_selected_archive_files=sum(r['selected'] for r in matches),mismatches=mismatches,missing_archive_members=wanted,archive_matches=matches,git_source_and_test_checks=git,zip_wrapper_note='codeflaws.zip contains the 63-file downloader/repository wrapper, not subject program data. Actual subject bytes are authenticated against codeflaws.tar.gz.',paper_membership_claim=False)
 (OUT/'original_archive_byte_verification.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ['archive_matches','git_source_and_test_checks','missing_archive_members']}))
if __name__=='__main__':main()
