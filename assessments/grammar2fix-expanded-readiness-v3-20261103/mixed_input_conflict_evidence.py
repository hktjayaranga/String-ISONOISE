#!/usr/bin/env python3
"""Record exact source and original-input facts behind old/v2 eligibility conflict."""
import hashlib,json,re
from pathlib import Path
OUT=Path(__file__).resolve().parent
ROOT=Path('/home/thilina-jayaranga/Documents/codeflaws/118-A-bug-18103516-18103560')
sources=[ROOT/'118-A-18103516.c',ROOT/'118-A-18103560.c']
inputs=sorted(p for p in ROOT.iterdir() if p.name.startswith(('input-','heldout-input-')) and p.is_file())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
records=[]
for p in inputs:
 b=p.read_bytes();m=re.search(rb'\S',b)
 first=b[m.start():m.start()+1] if m else b''
 records.append({'input_path':str(p),'input_sha256':sha(p),'first_nonspace_byte_hex':first.hex(),
                 'starts_with_numeric_token':bool(first and first in b'+-0123456789'),
                 'utf8_decodable':isinstance(b.decode('utf-8',errors='replace'),str) and b.decode('utf-8',errors='replace').encode('utf-8')==b})
body={'subject_identifier':'118-A-bug-18103516-18103560',
      'sources':[{'path':str(p),'sha256':sha(p),
                  'active_integer_scan':bool(re.search(r'scanf\s*\(\s*"%d"\s*,\s*&a\s*\)',p.read_text())),
                  'active_string_scan':bool(re.search(r'scanf\s*\(\s*"%s"',p.read_text())),
                  'integer_a_use_count':len(re.findall(r'\ba\b',p.read_text()))} for p in sources],
      'original_input_count':len(inputs),'numeric_prefix_count':sum(x['starts_with_numeric_token'] for x in records),
      'original_inputs':records,
      'interpretation':'Numeric scanf is active in syntax, but a is never read after assignment; on all recorded original inputs numeric conversion fails without consuming the leading string. Policy must define whether eligibility is syntactic or effective original-domain input.'}
(OUT/'mixed_input_conflict_evidence.json').write_text(json.dumps(body,indent=2)+'\n')
print(len(inputs),body['numeric_prefix_count'])
