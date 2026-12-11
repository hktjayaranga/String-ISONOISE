import pytest
from string_isonoise.grammar2fix.serialization import Serialization
from string_isonoise.exceptions import RepresentationError


@pytest.mark.parametrize("x", [("",), ("a_b",), ("a", ""), ("", ""), ("a", "b", "c")])
def test_round_trip(x):
    c = Serialization(len(x))
    assert c.deserialize(c.serialize(x)) == x


def test_ambiguous():
    with pytest.raises(RepresentationError):
        Serialization(2).serialize(("a_b", "c"))


def test_arity_and_restriction():
    for x in [("a",), ("a", "Z")]:
        with pytest.raises(RepresentationError):
            Serialization(2, "ab").serialize(x)
