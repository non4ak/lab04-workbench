from typing import Literal

from pydantic import BaseModel, Field


class Draft(BaseModel):
    dockerfile: str = Field(description="Complete Dockerfile with real line breaks")
    checks: list[str] = Field(description="One to three concrete smoke checks", min_length=1, max_length=3)


class Review(BaseModel):
    issues: list[str] = Field(description="Up to three blocking defects with fixes, empty if sound", max_length=3)


class Verdict(BaseModel):
    decision: Literal["APPROVE", "REVISE"] = Field(description="Readiness for publication")
    comments: list[str] = Field(description="Up to four required corrections", max_length=4)


class Result(BaseModel):
    draft: Draft = Field(description="Proposed build instructions")
    runtime: Review = Field(description="Runtime and dependency review")
    safety: Review = Field(description="Permissions and base image review")
    verdict: Verdict = Field(description="Final assessment")
