"""Uniform evidence predicates. Historical cohort decisions are not predicates."""
def engineering_build_eligible(original,compatibility):
    if compatibility is not None:
        return (compatibility.get('source_hashes_match') is True and bool(compatibility.get('commands')) and
                all(c.get('returncode')==0 for c in compatibility['commands']))
    return original.get('status') in ('BUILT','VERIFIED','PYTHON_NO_COMPILATION')
