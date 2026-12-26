"""The jobs taken from the queue. This is the contract with the backend (backend/judging/client.py,
backend/generator/judge.py). Unknown fields are ignored."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError


class _Model(BaseModel):
    model_config = ConfigDict(strict=True)


class Limits(_Model):
    timeMs: int = Field(ge=100, le=30_000)
    memoryMb: int = Field(ge=16, le=2048)


class TestPaths(_Model):
    """Relative to the bank folder."""

    __test__ = False  # not a pytest class
    input: str = Field(min_length=1, max_length=512)
    output: str = Field(min_length=1, max_length=512)


class _Job(_Model):
    id: str = Field(min_length=1, max_length=128)
    replyTo: str = Field(min_length=1, max_length=256)
    lang: str = Field(min_length=1, max_length=32)
    limits: Limits


class JudgeJob(_Job):
    """A player's program: run it on the bank's tests and give a verdict."""

    kind: Literal["judge"]
    code: str = Field(max_length=65_536)
    tests: list[TestPaths] = Field(min_length=1, max_length=200)
    includeOutput: bool = False


class ProgramRun(_Model):
    args: list[Annotated[str, Field(max_length=256)]] = Field(default=[], max_length=16)
    stdin: str = Field(default="", max_length=16 * 1024 * 1024)


class RunJob(_Job):
    """A program of the generator: run it on each input and return what it printed. Without runs it is
    only compiled."""

    kind: Literal["run"]
    code: str = Field(max_length=262_144)
    runs: list[ProgramRun] = Field(max_length=500)


_adapter: TypeAdapter[JudgeJob | RunJob] = TypeAdapter(Annotated[JudgeJob | RunJob, Field(discriminator="kind")])


def parse(value: dict) -> JudgeJob | RunJob:
    """Raises ValueError with the first problem."""
    try:
        return _adapter.validate_python(value)
    except ValidationError as err:
        first = err.errors(include_input=False, include_url=False)[0]
        raise ValueError(f"{'.'.join(map(str, first['loc']))}: {first['msg']}") from None
