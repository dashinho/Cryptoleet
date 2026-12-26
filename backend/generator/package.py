"""The "problem package" a language model drafts.

Draft is the shape the model is asked for: plain types only, which structured output needs.
ProblemPackage adds the real limits. Everything a model returns is checked against ProblemPackage
before it touches the database. Both use the JSON's own names (statementMd).
"""
import re
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, ValidationError, model_validator
from pydantic.alias_generators import to_camel

MAX_PROGRAM_BYTES = 64 * 1024


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, strict=True)


class DraftSample(CamelModel):
    input: str
    output: str


class DraftSizes(CamelModel):
    small: float
    medium: float
    large: float


class DraftPrograms(CamelModel):
    reference: str
    brute_force: str
    test_generator: str
    validator: str


class Draft(CamelModel):
    title: str
    statement_md: str
    tags: list[str]
    estimated_difficulty: float
    difficulty_note: str
    samples: list[DraftSample]
    test_sizes: DraftSizes
    programs: DraftPrograms


def _whole(value: Any) -> Any:
    return int(value) if isinstance(value, float) and value.is_integer() else value  # JSON's 1500.0


def _program(source: str) -> str:
    if not source:
        raise ValueError("is empty")
    if len(source.encode()) > MAX_PROGRAM_BYTES:
        raise ValueError(f"is over {MAX_PROGRAM_BYTES} bytes")
    return source


def _no_html(statement: str) -> str:
    if re.search(r"<\s*(script|iframe|object|embed|style)\b", statement, re.IGNORECASE):
        raise ValueError("statement contains raw HTML")
    return statement


def _text(shortest: int, longest: int, **more) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=shortest, max_length=longest, **more)


Whole = Annotated[int, BeforeValidator(_whole)]
Program = Annotated[str, AfterValidator(_program)]
SampleText = Annotated[str, Field(min_length=1, max_length=2000)]


class Sample(CamelModel):
    input: SampleText
    output: SampleText


class TestSizes(CamelModel):
    __test__ = False  # not a pytest class
    small: Annotated[Whole, Field(ge=1, le=50)]
    medium: Annotated[Whole, Field(ge=1)]
    large: Annotated[Whole, Field(ge=1, le=10_000_000)]

    @model_validator(mode="after")
    def in_order(self):
        if not self.small <= self.medium <= self.large:
            raise ValueError("testSizes must satisfy small <= medium <= large")
        return self


class Programs(CamelModel):
    reference: Program
    brute_force: Program
    test_generator: Program
    validator: Program


class ProblemPackage(CamelModel):
    """A draft with the right shape and sizes. It still has to pass the gates."""

    title: Annotated[str, _text(3, 80)]
    statement_md: Annotated[str, _text(50, 10_000), AfterValidator(_no_html)]
    tags: list[Annotated[str, _text(1, 30, to_lower=True)]] = Field(min_length=1, max_length=6)
    estimated_difficulty: Annotated[Whole, Field(ge=800, le=3000)]
    difficulty_note: Annotated[str, _text(1, 500)]
    samples: list[Sample] = Field(min_length=2, max_length=3)
    test_sizes: TestSizes
    programs: Programs


class MalformedPackage(Exception):
    pass


def first_problem(err: ValidationError) -> str:
    problem = err.errors(include_input=False, include_url=False)[0]
    where = ".".join(map(str, problem["loc"]))
    return f"{where}: {problem['msg']}" if where else problem["msg"]


def parse_package(raw: Any) -> ProblemPackage:
    """Raises MalformedPackage with the first problem."""
    try:
        return ProblemPackage.model_validate(raw)
    except ValidationError as err:
        raise MalformedPackage(first_problem(err)) from None
