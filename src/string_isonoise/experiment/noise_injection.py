from random import Random
from ..models import Label, Correction, NoiseManifest
from ..core.trusted_set import general_inputs
from ..exceptions import InfeasibleNoise
from ..io import evidence_digest, write_json, read_json


def plan_noise(T, context, *, subject: str, run_id: str, rate: float, seed: int):
    if not 0 < rate <= 1:
        raise InfeasibleNoise("Offline rate must be in (0,1]")
    eligible = general_inputs(T, context)
    requested = max(1, round(rate * len(eligible)))
    if requested > len(eligible):
        raise InfeasibleNoise("Requested corruption exceeds eligible pool (possibly empty Tgen)")
    chosen = sorted(Random(seed).sample(eligible, requested))
    changes = tuple(Correction(x, T[x], T[x].flipped()) for x in chosen)
    manifest = NoiseManifest(
        subject, run_id, evidence_digest(T), rate, seed, tuple(eligible), changes, requested, len(changes)
    )
    return manifest


def inject_noise(T, context, **kwargs):
    manifest = plan_noise(T, context, **kwargs)
    return apply_manifest(T, context, manifest), manifest


def apply_manifest(T, context, manifest: NoiseManifest):
    eligible = general_inputs(T, context)
    expected = max(1, round(manifest.rate * len(eligible)))
    if (
        manifest.schema_version != 1
        or not 0 < manifest.rate <= 1
        or manifest.evidence_sha256 != evidence_digest(T)
        or tuple(eligible) != manifest.eligible
        or manifest.number_applied != len(manifest.selected)
        or manifest.number_requested != expected
        or manifest.number_applied != expected
        or len({c.input for c in manifest.selected}) != expected
    ):
        raise InfeasibleNoise("Noise manifest does not match frozen evidence or sample count")
    selected = sorted(Random(manifest.seed).sample(eligible, expected)) if expected <= len(eligible) else []
    if sorted(c.input for c in manifest.selected) != selected:
        raise InfeasibleNoise("Noise manifest does not match its declared seeded selection")
    result = dict(T)
    for c in manifest.selected:
        if c.input not in eligible or T[c.input] != c.old or c.new != c.old.flipped():
            raise InfeasibleNoise("Manifest contains protected input or invalid label flip")
        if c.new is Label.FAIL and context.serialize(c.input) == "":
            raise InfeasibleNoise("Selected noise creates unsupported empty failing training example")
        result[c.input] = c.new
    return result


def save_manifest(path, manifest):
    write_json(path, manifest)


def load_manifest(path):
    row = read_json(path)
    row["eligible"] = tuple(tuple(x) for x in row["eligible"])
    row["selected"] = tuple(
        Correction(tuple(c["input"]), Label(c["old"]), Label(c["new"])) for c in row["selected"]
    )
    return NoiseManifest(**row)
