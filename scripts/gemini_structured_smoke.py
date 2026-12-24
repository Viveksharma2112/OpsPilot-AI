"""Single structured LangChain request, with no generated content or exceptions printed."""
import json
import logging

from app.core.config import get_settings
from app.integrations.gemini import GeminiProvider, ProviderError


def main():
    logging.disable(logging.CRITICAL)
    settings = get_settings().model_copy(update={"llm_retries": 0, "llm_max_requests": 1})
    try:
        provider = GeminiProvider(settings)
        result = provider.reason("diagnosis", {
            "scenario": "high_cpu", "observation": {"metrics": {"cpu_percent": 98}, "logs": []},
            "sources": [], "memories": [], "attempts": 0,
        })
        print(json.dumps({"status": "ok", "model": provider.model,
                          "structured_fields": sorted(result), "usage": provider.usage}))
        return 0
    except ProviderError as error:
        print(json.dumps({"status": "failed", "code": error.code}))
        return 1
    except Exception:  # noqa: BLE001 - no exception text may expose SDK credentials
        print(json.dumps({"status": "failed", "code": "structured_smoke_failed"}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
