from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StringConstraints
from typing import Annotated

from src.constants.workflow import Decision

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(Request):
    email: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    password: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class Import(Request):
    name: Name
    csv: Annotated[str, StringConstraints(min_length=1, max_length=1_000_000)]


class RunRequest(Request):
    dataset_id: Annotated[str, StringConstraints(min_length=36, max_length=36)]
    label: Name
    parameter: FiniteFloat


class ReviewRequest(Request):
    decision: Decision
    samples: Annotated[list[Annotated[str, StringConstraints(min_length=1, max_length=120)]], Field(max_length=500)]
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=1000)]


Grams = Annotated[int, Field(ge=0, le=10_000_000)]


class StockRequest(Request):
    carbon: Grams
    terra: Grams
    ochre: Grams
    ivory: Grams


class PlanRequest(Request):
    tolerance: Annotated[float, Field(ge=0.1, le=5.0)] = 0.5


class ConfirmRequest(Request):
    line: Annotated[int, Field(ge=1, le=2)]
    sample_id: Annotated[str, StringConstraints(min_length=1, max_length=120)]
    request_key: Annotated[str | None, StringConstraints(min_length=1, max_length=120)] = None
