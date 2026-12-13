"""Types shared by the naming engine and front ends."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    """A project description with optional constraints. None allows unlimited internal letters."""

    target: str
    description: str
    locks: tuple[str, ...] = ()
    banned: tuple[str, ...] = ()
    max_internal: int | None = 1
    limit: int = 5


@dataclass(frozen=True)
class Alignment:
    """Zero-based character offsets for the target in the original phrase."""

    positions: tuple[int, ...]
    internal: int
    cost: int


@dataclass(frozen=True)
class Candidate:
    phrase: str
    positions: tuple[int, ...]
    internal: int


@dataclass(frozen=True)
class Result:
    target: str
    candidates: tuple[Candidate, ...]
    message: str
