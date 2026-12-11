class StringISONOISEError(Exception):
    """Base for explicit research run failures."""


class InvalidEvidence(StringISONOISEError):
    pass


class RepresentationError(StringISONOISEError):
    pass


class ConfigurationError(StringISONOISEError):
    pass


class MutationSpaceExhausted(StringISONOISEError):
    """Exceptional termination, distinct from natural completion."""

    audit: dict | None = None


class InfeasibleNoise(StringISONOISEError):
    pass


class UnsuitableValidation(StringISONOISEError):
    pass


class UpstreamError(StringISONOISEError):
    pass


class OracleExecutionTimeout(StringISONOISEError):
    """One trusted buggy/golden execution exceeded its infrastructure limit."""

    def __init__(
        self,
        subject: str,
        implementation_role: str,
        program_input: tuple[str, ...],
        timeout_seconds: float,
    ) -> None:
        self.subject = subject
        self.implementation_role = implementation_role
        self.program_input = program_input
        self.timeout_seconds = timeout_seconds
        super().__init__(
            f"{subject} {implementation_role} execution timed out after "
            f"{timeout_seconds} seconds for input {program_input!r}"
        )

    def as_record(self) -> dict:
        return dict(
            outcome=type(self).__name__,
            subject=self.subject,
            implementation_role=self.implementation_role,
            input=self.program_input,
            timeout_seconds=self.timeout_seconds,
            reason=str(self),
        )
