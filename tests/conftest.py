import pytest
from string_isonoise.models import Label
from string_isonoise.core.context import Grammar2FixContext


@pytest.fixture
def context():
    return Grammar2FixContext.from_input(("aa",), "a")


@pytest.fixture
def evidence():
    return {("aa",): Label.FAIL, ("a",): Label.FAIL, ("b",): Label.PASS, ("c",): Label.FAIL}
