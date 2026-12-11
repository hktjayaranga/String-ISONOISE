"""Lossless JSON state export of upstream OG; prediction uses upstream DFAparser."""

import builtins
from types import ModuleType
from functools import lru_cache
from .dfa_adapter import upstream_root, load_dfa
from ..models import Label


@lru_cache(maxsize=1)
def load_parser():
    dependency = ModuleType("DFA")
    dependency.DFA = load_dfa()
    original = builtins.__import__

    def importer(name, *args, **kwargs):
        return dependency if name == "DFA" else original(name, *args, **kwargs)

    module = ModuleType("_sison_upstream_parser")
    module.__dict__["__builtins__"] = dict(vars(builtins), __import__=importer)
    p = upstream_root() / "DFA_Grammar/DFAparser.py"
    exec(compile(p.read_bytes(), str(p), "exec"), module.__dict__)
    return module.DFAparser


def dump_parsers(parsers, multiple_inputs):
    result = []
    for parser in parsers:
        states = parser.getDFAStateList()
        result.append(
            dict(
                fmin=parser.getfmin(),
                assignment=parser.getfmin_assignment(),
                negative_assignment=parser.get_neg_fmin_assignment(),
                start=parser.getDFA().get_start_state().name,
                states={
                    name: dict(
                        final=s.isFinal(),
                        start=s.isStart(),
                        transitions=None
                        if s.getTransitions() is None
                        else {c: t if t == "self" else t.name for c, t in s.getTransitions().items()},
                    )
                    for name, s in states.items()
                },
            )
        )
    return dict(
        schema_version=1,
        oracle_kind="OG_complete_Grammar2Fix",
        multiple_inputs=multiple_inputs,
        parsers=result,
    )


class CompleteOracle:
    def __init__(self, data, codec):
        if data.get("oracle_kind") != "OG_complete_Grammar2Fix" or data.get("schema_version") != 1:
            raise ValueError("Not a complete Grammar2Fix oracle artifact")
        self.codec, self.parsers = codec, []
        DFA, Parser = load_dfa(), load_parser()
        State = type(DFA().get_start_state())
        for row in data["parsers"]:
            states = {
                name: State(name, isStart=s["start"], isFinal=s["final"]) for name, s in row["states"].items()
            }
            for name, s in row["states"].items():
                trans = s["transitions"]
                states[name].setTransitions(
                    None
                    if trans is None
                    else {c: "self" if t == "self" else states[t] for c, t in trans.items()}
                )
            dfa = DFA()
            dfa.set_state_list(states)
            dfa.set_start_state(states[row["start"]])
            # Already-generalized state graph: avoid running __init__ generalization twice.
            parser = Parser.__new__(Parser)
            for name, value in dict(
                dfa=dfa,
                fmin=row["fmin"],
                fmin_assignment=row["assignment"],
                neg_fmin_assignment=row["negative_assignment"],
                multiple_inputs=data["multiple_inputs"],
            ).items():
                setattr(parser, "_DFAparser__" + name, value)
            self.parsers.append(parser)

    def __call__(self, x):
        s = self.codec.serialize(x)
        return Label.FAIL if any(p.isAccepting(s) for p in self.parsers) else Label.PASS
