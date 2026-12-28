"""Every automated app test is offline and uses isolated workspace-local storage."""
import hashlib
import math
import os
import re

import pytest
from pydantic import SecretStr

# Set before app.main is imported during collection; never consult live provider/DB defaults.
os.environ["OPSPILOT_LLM_PROVIDER"] = "deterministic_mock"
os.environ["OPSPILOT_PERSISTENCE_BACKEND"] = "memory"


class TestEmbedding:
    name = "test-only-token-hash-64"

    def embed(self, texts):
        vectors = []
        for text in texts:
            vector = [0.0] * 64
            for token in re.findall(r"[a-z]+", text.lower()):
                index = int(hashlib.sha256(token.encode()).hexdigest()[:8], 16) % 64
                vector[index] += 1
            norm = math.sqrt(sum(value ** 2 for value in vector)) or 1
            vectors.append([value / norm for value in vector])
        return vectors


@pytest.fixture(autouse=True)
def offline_app(monkeypatch, tmp_path):
    from app.core.config import Settings
    from app.services.knowledge import KnowledgeService
    settings = Settings(_env_file=None, llm_provider="deterministic_mock",
                        data_dir=tmp_path, GEMINI_API_KEY=None,
                        admin_setup_token=SecretStr("test-setup-token-123456"))
    monkeypatch.setattr("app.main.get_settings", lambda: settings)
    # Legacy unit tests isolate adapters; test_mcp exercises real stdio explicitly.
    monkeypatch.setattr("app.main.make_tools", lambda settings: None)
    monkeypatch.setattr("app.main.make_knowledge",
                        lambda settings: KnowledgeService(settings.data_dir, TestEmbedding()))


@pytest.fixture
def knowledge(tmp_path):
    from app.services.knowledge import KnowledgeService
    return KnowledgeService(tmp_path, TestEmbedding())
