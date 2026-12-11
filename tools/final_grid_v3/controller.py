"""V3 controller adapter: only the independent verifier module changes."""
from tools.final_grid_v2 import controller as _v2


def install_signals():
    return _v2.install_signals()


def run_campaign(path):
    original = _v2.run

    def v3_run(command, *args, **kwargs):
        command = list(command)
        if command[:3] == [command[0], '-m', 'tools.final_grid_v2.verification']:
            command[2] = 'tools.final_grid_v3.verification'
        return original(command, *args, **kwargs)

    _v2.run = v3_run
    try:
        return _v2.run_campaign(path)
    finally:
        _v2.run = original
