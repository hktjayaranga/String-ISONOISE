"""All literal local-path references, including explicitly non-current targets."""
from collections import Counter
import re
from .common import *


def main():
    refs=[]
    def add(value,origin,pointer):
        if not value.startswith(('/home/','/tmp/','/usr/','/ABSOLUTE/','/nonexistent')):return
        if '\n' in value or len(value)>4096:return
        text=value
        if '#' in text and text.rsplit('#',1)[1].isdigit():text=text.rsplit('#',1)[0]
        p=Path(text)
        try:exists=p.exists()
        except OSError:exists=False
        if exists:kind='EXISTS'
        elif value.startswith('/tmp/'):kind='HISTORICAL_TEMP_OR_SYNTHETIC_REFERENCE'
        elif value.startswith(('/ABSOLUTE/','/nonexistent')):kind='EXPLICIT_PLACEHOLDER_OR_NEGATIVE_TEST'
        elif '/PENDING' in value or ('data/expanded-production-candidates-v11' in value):kind='INTENTIONALLY_UNCREATED_PRODUCTION_DESTINATION'
        elif origin.startswith('corrections/'):kind='ARCHIVED_SUPERSEDED_REFERENCE'
        else:kind='MISSING_REQUIRES_CONTEXT'
        refs.append(dict(origin=origin,pointer=pointer,path=value,exists=exists,classification=kind))
    def walk(value,origin,pointer=''):
        if isinstance(value,str):add(value,origin,pointer)
        elif isinstance(value,dict):
            for k,v in value.items():walk(v,origin,pointer+'/'+str(k))
        elif isinstance(value,list):
            for i,v in enumerate(value):walk(v,origin,pointer+'/'+str(i))
    for p in sorted(V11.rglob('*')):
        if not p.is_file():continue
        origin=str(p.relative_to(V11))
        if p.suffix=='.json':walk(strict_json(p.read_text()),origin)
        elif p.suffix=='.jsonl':
            for i,line in enumerate(p.read_text().splitlines()):walk(strict_json(line),origin,'line'+str(i+1))
        elif p.suffix=='.md':
            for i,line in enumerate(p.read_text().splitlines()):
                for value in re.findall(r'\]\((/[^)]+)\)',line):add(value,origin,'markdown_line_'+str(i+1))
    missing=[r for r in refs if r['classification']=='MISSING_REQUIRES_CONTEXT']
    create(OUT/'literal_path_reference_inventory.json',dict(references=refs,
        counts=dict(Counter(r['classification'] for r in refs)),missing_requires_context=missing))
    print('PATH_REFERENCES',len(refs),'MISSING_REQUIRES_CONTEXT',len(missing))
    for r in missing[:30]:print(r['origin'],r['pointer'],r['path'])


if __name__=='__main__':main()
