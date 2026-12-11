from random import Random
from string import ascii_uppercase, digits, ascii_lowercase
from typing import Callable, Collection
from ..models import ProgramInput
from ..exceptions import MutationSpaceExhausted, RepresentationError
from .context import Grammar2FixContext

INSERTION_ALPHABET = ascii_uppercase + digits + ascii_lowercase + "()"
OPERATORS = ("Delete", "Insert", "Shuffle")
MAX_ATTEMPTS = 1000


def mutate_component(s: str, rng: Random) -> str:
    for _ in range(rng.randint(1, 19)):
        op = rng.choice(OPERATORS)
        while op == "Delete" and len(s) <= 1:
            op = rng.choice(OPERATORS)
        if op == "Delete":
            pos = rng.randrange(len(s))
            s = s[:pos] + s[pos + 1 :]
        elif op == "Insert":
            char = rng.choice(INSERTION_ALPHABET)
            pos = rng.randrange(len(s) + 1)
            s = s[:pos] + char + s[pos:]
        else:
            chars = list(s)
            rng.shuffle(chars)
            s = "".join(chars)
    return s


def mutate_string(
    x: ProgramInput,
    excluded: Collection[ProgramInput],
    context: Grammar2FixContext,
    rng: Random,
    valid: Callable[[ProgramInput], bool] | None = None,
) -> ProgramInput:
    context.serialize(x)
    for _ in range(MAX_ATTEMPTS):
        candidate = tuple(mutate_component(s, rng) for s in x)
        if candidate == x or candidate in excluded or (valid is not None and not valid(candidate)):
            continue
        try:
            serialized = context.serialize(candidate)
        except RepresentationError:
            continue
        if serialized and context.deserialize(serialized) == candidate:
            return candidate
    raise MutationSpaceExhausted(f"No usable neighbour after {MAX_ATTEMPTS} attempts for {x!r}")


MutateString = mutate_string
