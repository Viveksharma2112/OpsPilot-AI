from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.safety import contains_secret
from app.schemas.incident import Scenario


class KnowledgeDocument(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    document_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{2,59}$")
    title: str = Field(min_length=3, max_length=120)
    scenario: Scenario
    content: str = Field(min_length=40, max_length=20000)

    @model_validator(mode="after")
    def no_credentials(self):
        if contains_secret(self.title + "\n" + self.content):
            raise ValueError("Document rejected: possible credentials")
        return self


class KnowledgeQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    query: str = Field(min_length=3, max_length=500)
    scenario: Scenario | None = None
    limit: int = Field(default=3, ge=1, le=5)
