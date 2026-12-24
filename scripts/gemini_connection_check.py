"""One small generation request. Never emit credentials, responses, or exception details."""
import json
import logging
from pathlib import Path

import httpx
from dotenv import dotenv_values


def main():
    logging.disable(logging.CRITICAL)
    config = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
    key = config.get("GEMINI_API_KEY")
    model = config.get("OPSPILOT_GEMINI_MODEL", "gemini-3.5-flash-lite")
    if model not in {"gemini-3.5-flash-lite"}:
        print(json.dumps({"status": "blocked", "reason": "model_not_free_tier_allowlisted"}))
        return 1
    if not key:
        print(json.dumps({"status": "missing_key"}))
        return 1
    try:
        response = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": key},
            json={"contents": [{"parts": [{"text": "Reply only OK."}]}],
                  "generationConfig": {"maxOutputTokens": 16, "temperature": 0}},
            timeout=20,
        )
        result = {"model": model, "http_status": response.status_code,
                  "status": "ok" if response.is_success else "unavailable"}
        if response.is_success:
            data = response.json()
            result["has_candidate"] = bool(data.get("candidates"))
            result["usage"] = {k: v for k, v in data.get("usageMetadata", {}).items()
                               if k.endswith("TokenCount") and isinstance(v, int)}
        print(json.dumps(result))
        return 0 if response.is_success else 1
    except Exception:  # noqa: BLE001 - do not print SDK/network exceptions containing credentials
        print(json.dumps({"status": "connection_failed", "model": model}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
