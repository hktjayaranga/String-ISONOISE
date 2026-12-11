from __future__ import annotations
from dataclasses import replace
from random import Random
from pathlib import Path
from .. import GRAMMAR2FIX_COMMIT
from ..models import Label, ProvenanceRecord, ProgramInput, TrainingSet
from ..exceptions import InvalidEvidence, ConfigurationError
from ..io import write_json, write_jsonl, evidence_rows, evidence_digest
from .serialization import Serialization


class QueryRecorder:
    """Per-run capture. Online noise: Bernoulli on first learning query per input,
    cached thereafter, never on seed discovery, evaluation, or trusted f.
    """

    def __init__(
        self,
        subject: str,
        seed: int,
        *,
        online_rate: float = 0.0,
        noise_seed: int | None = None,
        allowed_characters: str | None = None,
    ):
        if not 0 <= online_rate <= 1:
            raise ConfigurationError("online_rate must be in [0,1]")
        if online_rate and noise_seed is None:
            raise ConfigurationError("Online noise requires an explicit noise seed")
        self.subject, self.seed, self.rate = subject, seed, online_rate
        self.noise_seed = noise_seed
        self.allowed_characters = allowed_characters
        self.rng = Random(seed if noise_seed is None else noise_seed)
        self.active = False
        self.T: TrainingSet = {}
        self.provenance: list[ProvenanceRecord] = []
        self.events: list[dict] = []
        self.stage, self.branch_id = "grammar_extension", "initial"
        self.branch_fmin: str | None = None
        self.f: ProgramInput | None = None
        self.codec: Serialization | None = None
        self.fmin: str | None = None
        self.branch_count = -1
        self.learning_calls = 0
        self.new_queries = 0

    def begin(self, f):
        self.f = tuple(f)
        self.codec = Serialization(len(self.f), self.allowed_characters)
        self.codec.serialize(self.f)
        self.active = True
        self.T[self.f] = Label.FAIL
        self.provenance.append(ProvenanceRecord(self.f, 0, "trusted_seed", "initial"))

    def record(self, x, true_label: Label, cache_hit: bool) -> Label:
        if not self.active:
            return true_label
        x = tuple(x)
        if self.codec is None:
            raise InvalidEvidence("Recorder has not begun a selected learning run")
        self.codec.serialize(x)
        self.learning_calls += 1
        is_new = x not in self.T
        corrupted = is_new and x != self.f and self.rate > 0 and self.rng.random() < self.rate
        answer = self.T.get(x, true_label.flipped() if corrupted else true_label)
        if self.rate == 0 and x in self.T and answer != true_label:
            raise InvalidEvidence("Conflicting clean labels in selected learning run")
        self.T[x] = answer
        self.new_queries += not cache_hit
        self.provenance.append(
            ProvenanceRecord(x, len(self.provenance), self.stage, self.branch_id, self.branch_fmin, cache_hit)
        )
        self.events.append(
            dict(
                input=x,
                query_order=len(self.provenance) - 1,
                true_label=true_label,
                recorded_label=answer,
                injected_now=bool(corrupted),
                returned_mistake=answer != true_label,
                new_input=is_new,
                cache_hit=cache_hit,
            )
        )
        return answer

    def minimized(self, fmin: str, start_index: int):
        if self.branch_count == 0:
            self.fmin = fmin
        self.branch_fmin = fmin
        for i in range(start_index, len(self.provenance)):
            self.provenance[i] = replace(self.provenance[i], branch_fmin=fmin)

    def export(self, output: Path, *, benchmark: str, benchmark_identity: dict, run_id: str, settings: dict):
        if not self.fmin or self.f is None:
            raise InvalidEvidence("Upstream produced an empty or missing initial fmin")
        write_jsonl(output / "evidence.jsonl", evidence_rows(self.T))
        write_jsonl(output / "provenance.jsonl", self.provenance)
        write_jsonl(output / "online_noise.jsonl", self.events)
        write_json(
            output / "context.json",
            dict(
                subject=self.subject,
                benchmark_type=settings.get("benchmark_type", "QuixBugs"),
                allowed_characters=self.allowed_characters,
                f=self.f,
                fmin=self.fmin,
                multiple_inputs=len(self.f) > 1,
                grammar2fix_commit=GRAMMAR2FIX_COMMIT,
                benchmark_path=benchmark,
                benchmark_identity=benchmark_identity,
                run_seed=self.seed,
                run_id=run_id,
            ),
        )
        mistakes = sum(e["injected_now"] for e in self.events)
        eligible = sum(e["new_input"] and tuple(e["input"]) != self.f for e in self.events)
        returned = sum(e["returned_mistake"] for e in self.events)
        write_json(
            output / "manifest.json",
            dict(
                schema_version=1,
                condition="online_noisy" if self.rate else "clean",
                scope="selected_learning_run",
                evidence_sha256=evidence_digest(self.T),
                settings=settings,
                seed=self.seed,
                online_rate=self.rate,
                noise_seed=self.noise_seed,
                online_sampling="bernoulli_first_unique_learning_input_cached",
                learning_calls=self.learning_calls,
                new_learning_queries=self.new_queries,
                eligible_unique_inputs=eligible,
                injected_mistakes=mistakes,
                realized_unique_noise_rate=mistakes / eligible if eligible else 0.0,
                returned_mistakes=returned,
                realized_query_noise_rate=returned / self.learning_calls if self.learning_calls else 0.0,
            ),
        )
