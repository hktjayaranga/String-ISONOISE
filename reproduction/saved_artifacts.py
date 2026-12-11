"""Lossless transport verification; no original paths are dereferenced."""
import gzip,hashlib,io,stat
from pathlib import PurePosixPath

def digest(blob):return hashlib.sha256(blob).hexdigest()
def read_input(repo,entry):
    name=entry.get('stored_path',entry['path']);rel=PurePosixPath(name)
    if rel.is_absolute() or '..' in rel.parts:raise ValueError('Unsafe input path: '+name)
    p=repo/name
    if p.is_symlink() or not p.resolve().is_relative_to(repo.resolve()) or not stat.S_ISREG(p.stat().st_mode):raise ValueError('Missing/unsafe input: '+name)
    raw=p.read_bytes()
    expected=entry.get('stored_sha256',entry['sha256']);size=entry.get('stored_bytes',entry['bytes'])
    if len(raw)!=size or digest(raw)!=expected:raise ValueError('input integrity: '+name)
    if entry.get('compression')=='gzip':
        with gzip.GzipFile(fileobj=io.BytesIO(raw),mode='rb') as f:original=f.read(entry['bytes']+1)
    else:original=raw
    if len(original)!=entry['bytes'] or digest(original)!=entry['sha256']:raise ValueError('Decompressed original identity differs: '+entry['path'])
    return original
