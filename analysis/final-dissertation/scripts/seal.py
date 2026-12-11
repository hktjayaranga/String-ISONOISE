#!/usr/bin/env python3
import hashlib,json,zipfile
from pathlib import Path
OUT=Path(__file__).resolve().parents[1]
def main():
    review=OUT/'validation/VISUAL_REVIEW.json'
    if review.exists():
        record=json.loads(review.read_text())
        assert record['status']=='PASS' and len(record['reviewed_png_sha256'])==18
        for name,digest in record['reviewed_png_sha256'].items():
            assert hashlib.sha256((OUT/'figures'/name).read_bytes()).hexdigest()==digest,'Rendered figure changed since visual review: '+name
    files=[p for p in sorted(OUT.rglob('*')) if p.is_file() and 'runtime' not in p.relative_to(OUT).parts and p.name not in ['FINAL_ANALYSIS_BUNDLE.zip','SHA256SUMS.json'] and '__pycache__' not in p.parts]
    hashes={str(p.relative_to(OUT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    (OUT/'SHA256SUMS.json').write_text(json.dumps(hashes,indent=2,sort_keys=True)+'\n')
    with zipfile.ZipFile(OUT/'FINAL_ANALYSIS_BUNDLE.zip','w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in files+[OUT/'SHA256SUMS.json']:z.write(p,'final-dissertation/'+str(p.relative_to(OUT)))
    print('Sealed',len(files),'files; runtime excluded from portable bundle')
if __name__=='__main__':main()
