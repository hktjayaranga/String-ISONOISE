from .common import *


def implementation_snapshot():
    canonical=read(CANONICAL)
    paths={Path(r['path']).resolve() for r in read(canonical['bindings']['implementation']['path'])}
    paths.update(p.resolve() for p in Path(__file__).parent.glob('*.py'))
    paths.update(p.resolve() for p in (ROOT/'tools/expanded_v7').glob('*.py'))
    paths.update(p.resolve() for p in (ROOT/'tools/expanded_v9').glob('*.py'))
    paths.update(p.resolve() for p in (ROOT/'tools/expanded_v12').glob('*.py'))
    return [dict(path=str(p),sha256=sha(p)) for p in sorted(paths)]


def snapshot():
    from tools.expanded_v9.common import environment_snapshot
    from string_isonoise.grammar2fix.dfa_adapter import upstream_root,verify_upstream
    upstream=upstream_root();verify_upstream(upstream)
    import shutil
    result=dict(runtime=environment_snapshot(),upstream_root=str(upstream),
        upstream_manifest_sha256=sha(upstream.parent/'grammar2fix.sha256.json'),
        frozen_algorithm_sha256=digest({str(p.relative_to(ROOT)):sha(p) for p in sorted((ROOT/'src').rglob('*.py'))}))
    result['executables']={name:dict(path=str(Path(shutil.which(name)).resolve()),sha256=sha(Path(shutil.which(name)).resolve())) for name in ('gcc','echo','gnutimeout')}
    result['python_executable']=dict(path=str(Path(sys.executable).resolve()),sha256=sha(Path(sys.executable).resolve()))
    import importlib.metadata
    import subprocess
    result['installed_package_content']={}
    for name in ('numpy','scipy','scikit-learn','PyYAML','joblib','threadpoolctl'):
        distribution=importlib.metadata.distribution(name)
        contents={str(p):sha(distribution.locate_file(p)) for p in distribution.files or ()
            if '__pycache__' not in str(p) and distribution.locate_file(p).is_file()}
        if not contents:raise ValueError('Missing installed dependency content '+name)
        result['installed_package_content'][name]=dict(version=distribution.version,files=len(contents),content_sha256=digest(contents))
    result['compiler_runtime_libraries']={}
    for name in ('libubsan.so','libgcc_s.so.1','libstdc++.so.6','libc.so.6','libm.so.6'):
        run=subprocess.run(['gcc','-print-file-name='+name],capture_output=True,text=True,timeout=5,check=True)
        p=Path(run.stdout.strip()).resolve()
        if not p.is_file():raise ValueError('Missing compiler runtime '+name)
        result['compiler_runtime_libraries'][name]=dict(path=str(p),sha256=sha(p))
    return result
