"""Prespecified exact-output controls for the pure token replay optimization."""
from .common import *


def main():
    from . import integration_controls as controls
    from .cached_controller import perform
    def run(settings,**kwargs):
        settings=dict(settings,unit_id=digest(['V11_TOKEN_REPLAY_CONTROL',settings['unit_id']]))
        return perform(settings,**kwargs)
    controls.OUT=OUT/'token_replay_cross_family'
    controls.perform=run
    controls.main()


if __name__=='__main__':main()
