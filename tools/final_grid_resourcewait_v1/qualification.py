"""Use the already approved swap-safe qualifier proof at every live gate."""
from tools.final_grid_oom_v1.verify import verify

def validate(c):
    return verify(c,c['host_qualification'])
