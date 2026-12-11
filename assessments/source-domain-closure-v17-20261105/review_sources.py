"""Read-only focused source/query review. Never compiles, labels or generates data."""
import ast
import csv
import json
import re
from collections import Counter
from pathlib import Path

from tools.expanded_v16.common import OUT, OUTPUT, ROOT, inventory, key, read, sha, digest, create, files
from tools.expanded_v7.packaging import source_input

DEST = Path(__file__).resolve().parent


def stripped(text):
    text = re.sub(r'/\*.*?\*/', lambda m: '\n' * m[0].count('\n'), text, flags=re.S)
    return re.sub(r'//[^\n]*', '', text)


def number(expr, defines):
    for name, value in defines.items():
        expr = re.sub(r'\b' + re.escape(name) + r'\b', value, expr)
    if not re.fullmatch(r'[\d\s()+*\-]+', expr):
        return None
    node = ast.parse(expr, mode='eval')
    if any(not isinstance(n, (ast.Expression, ast.Constant, ast.BinOp, ast.UnaryOp,
                             ast.Add, ast.Sub, ast.Mult, ast.USub, ast.UAdd)) for n in ast.walk(node)):
        return None
    return eval(compile(node, '<numeric C array size>', 'eval'), {'__builtins__': {}})


def source_findings(path, inputs):
    text = Path(path).read_text(errors='replace'); code = stripped(text)
    defines = dict(re.findall(r'^\s*#define\s+(\w+)\s+([\d\s()+*\-]+)$', code, re.M))
    arrays = {}
    for m in re.finditer(r'\bchar\s+([^;]+);', code):
        for decl in re.finditer(r'\b(\w+)\s*((?:\[[^\]]+\])+)', m[1]):
            dimensions=[number(v,defines) for v in re.findall(r'\[([^\]]+)\]',decl[2])]
            cap = None if None in dimensions else __import__('math').prod(dimensions)
            if cap is not None: arrays[decl[1]] = cap
    findings=[]
    for m in re.finditer(r'\b(scanf|gets)\s*\(\s*(?:"([^"\n]*)"\s*,\s*)?&?\s*(\w+)(?:\s*\+\s*(\d+))?', code):
        fn, fmt, var, offset = m.groups()
        if fn=='scanf' and (fmt is None or '%s' not in fmt): continue
        cap=arrays.get(var)
        if cap is None: continue
        cap-=int(offset or 0)
        examples=[]
        for inp in inputs:
            value=inp['input'][0]
            serialized=value+'\n'  # approved GNU echo single argument path
            match=re.search(r'\S+', serialized) if fn=='scanf' else None
            token=match[0] if match else serialized.split('\n')[0] if fn=='gets' else ''
            if len(token.encode('utf-8'))>=cap:
                examples.append(dict(inp,token_bytes=len(token.encode('utf-8'))))
        findings.append(dict(kind='UNBOUNDED_STRING_READ',line=code[:m.start()].count('\n')+1,
                             variable=var,capacity_bytes=cap,statement=m[0],
                             counterexample_count=len(examples),counterexamples=examples[:3],
                             interpretation='Source-proven NUL/buffer overflow for these existing inputs; not a new execution or semantic label.'))
    # Exact manually inspected unchecked index families; no AST proof claimed.
    return text, findings


def main():
    subjects,splits=inventory()
    prior=read(OUT/'production_continuation_run_001/partial_production_verification_report.json')
    done={tuple(p['subject']) for p in prior['packages']}; failed=tuple(prior['failed_subject'])
    remaining=[s for s in subjects if key(s) not in done|{failed}]
    assert len(remaining)==185
    result=[]; refs={}; source_bundle=[]
    for subject in remaining:
        identity=key(subject); split=splits[identity]; inputs=[]
        for partition in ('training','validation'):
            for row in split[partition]:
                inputs.append(dict(input=list(source_input(row)),origin=partition,
                                   path=row.get('input_path'),input_identity_sha256=digest(list(source_input(row)))))
        evidence=Path(split.get('clean_evidence_path','/nonexistent'))
        query=evidence/'provenance.jsonl'
        if query.is_file():
            refs[str(query)]=sha(query)
            for line,raw in enumerate(query.read_text().splitlines(),1):
                row=json.loads(raw)
                inputs.append(dict(input=row['input'],origin='V4_DISPOSABLE_SAVED_QUERY_NOT_PRODUCTION',
                                   path=str(query),line=line,stage=row.get('stage'),input_identity_sha256=digest(row['input'])))
        findings=[]; raw_sources={}
        for role in ('buggy','golden'):
            path=subject[role+'_program_path']; assert sha(path)==subject[role+'_sha256']
            refs[path]=sha(path)
            text, found=source_findings(path,inputs);raw_sources[role]=text
            findings += [dict(f,role=role,path=path,source_sha256=sha(path)) for f in found]
            source_bundle.append(dict(subject=list(identity),role=role,path=path,sha256=sha(path),source=text))
        sid=identity[1]
        alphabet_rule=None
        if identity[0]=='Codeflaws' and sid.startswith(('236-A-','276-B-')):
            alphabet_rule='LOWERCASE_OFFSET_UNCHECKED'
            capacity=26 if sid.startswith(('236-A-','276-B-bug-10441668')) else 27 if sid.startswith(('276-B-bug-16707425','276-B-bug-5933556','276-B-bug-5933573')) else 30
            bad=[v for v in inputs if any(not (0<=ord(c)-97<capacity) for c in v['input'][0])]
        elif sid=='316-A2-bug-3868271-3868327':
            alphabet_rule='ISALPHA_GUARD_INSUFFICIENT_FOR_TAG_10'
            bad=[v for v in inputs if any(c.isascii() and c.isalpha() and not ('A'<=c<='J') for c in v['input'][0])]
        else: bad=[]
        if alphabet_rule:
            for role,text in raw_sources.items():
                lines=[dict(line=i,statement=l) for i,l in enumerate(text.splitlines(),1)
                       if any(token in l for token in ("-'a'","- 'a'",'-97',"-'A'"))]
                findings.append(dict(kind=alphabet_rule,role=role,path=subject[role+'_program_path'],
                                     source_sha256=subject[role+'_sha256'],source_lines=lines,
                                     counterexample_count=len(bad),counterexamples=bad[:3],
                                     interpretation='Actual saved input plus reviewed unchecked index proves a source-domain conflict; no diagnostic execution or semantic label invented.'))
        # Explicitly retain indeterminate-state concerns as risks, not measured failures.
        uninitialized=identity[0].startswith('IntroClass') and any(
            re.search(r'\b(?:while\s*\(\s*(?:character|next|code|entry|c|letter)\s*!=|if\s*\(\s*c\s*==)', stripped(t))
            for t in raw_sources.values())
        uninit_hashes=('0c80a86981d23c','4ae212cd1b5823','40a7ea36a586df','3ffcdcd11d6c58')
        if uninitialized or any(subject['buggy_sha256'].startswith(h) for h in uninit_hashes):
            findings.append(dict(kind='POTENTIAL_UNINITIALIZED_STATE',role='buggy',
                                 path=subject['buggy_program_path'],
                                 interpretation='Needs targeted compiler/data-flow review; historical repeatability/UBSan success does not certify initialized state. No new failure count inferred.'))
        if any(f.get('counterexample_count',0)>0 for f in findings):
            category='CONFIRMED_DOMAIN_CONFLICT'
        elif findings:
            category='POTENTIAL_RISK_REQUIRING_VERIFICATION'
        elif not query.is_file():
            category='INSUFFICIENT_EVIDENCE'
        else:
            category='CONFIRMED_SAFE_WITHIN_OBSERVED_EVIDENCE'
        result.append(dict(subject=list(identity),subject_source=subject,classification=category,
                           reviewed_input_records=len(inputs),distinct_observed_inputs=len({tuple(v['input']) for v in inputs}),
                           maximum_observed_component_bytes=max(len(c.encode()) for v in inputs for c in v['input']),
                           saved_query_path=str(query) if query.is_file() else None,
                           findings=findings,limitations='Read-only source/observed-query review, not future safety certification; no new program execution. Regex buffer extraction is conservative, not a complete C parser. Original-domain restrictions without demonstrated unsafe execution are not automatic exclusions.'))
    create(DEST/'verified_remaining_185_domain_inventory.json',dict(scope='FOCUSED_READ_ONLY_NOT_PRODUCTION',subjects=result))
    create(DEST/'verified_reviewed_source_evidence.json',source_bundle)
    create(DEST/'verified_reviewed_file_fingerprints.json',refs)
    with (DEST/'verified_remaining_185_domain_inventory.csv').open('x',newline='') as f:
        w=csv.writer(f);w.writerow(['family','subject_id','classification','findings','distinct_observed_inputs','maximum_observed_component_bytes'])
        for row in result:w.writerow(row['subject']+[row['classification'],json.dumps(row['findings']),row['distinct_observed_inputs'],row['maximum_observed_component_bytes']])
    print(json.dumps(dict(counts=dict(Counter(x['classification'] for x in result)),
                         confirmed=[r['subject'] for r in result if r['classification']=='CONFIRMED_DOMAIN_CONFLICT']),indent=2))


if __name__=='__main__':main()
