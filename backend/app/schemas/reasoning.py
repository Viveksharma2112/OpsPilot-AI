from pydantic import BaseModel, ConfigDict, Field


class StructuredResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(min_length=1, max_length=2000)
    evidence: list[str] = Field(max_length=8)
    source_ids: list[str] = Field(max_length=8)


class ProposedAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str = Field(min_length=1, max_length=60)
    description: str = Field(min_length=1, max_length=300)


class StructuredPlan(StructuredResult):
    steps: list[ProposedAction] = Field(min_length=2, max_length=2)
