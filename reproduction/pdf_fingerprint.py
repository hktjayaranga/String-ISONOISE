"""Strict Cairo-PDF logical-object fingerprint, ignoring dates and derived offsets.

Not a general visual-equivalence algorithm. Unexpected PDF layouts fail closed.
All drawing/font bytes and non-date metadata remain in the fingerprint.
"""
import hashlib,json,re,zlib
DATE=rb'/(?:CreationDate|ModDate)\s*\([^)]*\)'
def fingerprint(blob):
    objects={int(m[1]):m[2] for m in re.finditer(rb'(?m)^(\d+) 0 obj\s*\n(.*?)\nendobj',blob,re.S)}
    if not objects:raise ValueError('Unsupported PDF object layout')
    lengths=set();result=[]
    for key,value in objects.items():
        if b'stream\n' not in value:continue
        head,_=value.split(b'stream\n',1);lengths.update(int(x) for x in re.findall(rb'/Length\s+(\d+)\s+0 R',head))
    for key,value in sorted(objects.items()):
        if key in lengths and value.strip().isdigit():continue
        if b'stream\n' in value:
            head,data=value.split(b'stream\n',1);data=data.rsplit(b'\nendstream',1)[0]
            if b'/Type /XRef' in head:continue
            head=re.sub(rb'/Length\s+(?:\d+\s+0 R|\d+)',b'/Length NORMALIZED',head)
            if b'/FlateDecode' in head:data=zlib.decompress(data)
            value=head+b'\nDECODED_STREAM\n'+re.sub(DATE,b'/DATE_NORMALIZED',data)
        else:value=re.sub(DATE,b'/DATE_NORMALIZED',value)
        result.append([key,hashlib.sha256(value).hexdigest()])
    return hashlib.sha256(json.dumps(result,separators=(',',':')).encode()).hexdigest()
