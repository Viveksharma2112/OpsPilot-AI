"""Check RAG citations and durable memory via the running mock API and an independent DB reader."""
import httpx
from app.core.config import get_settings
from app.repositories.memory import EpisodeMemory


def main():
    with httpx.Client(base_url="http://127.0.0.1:5173/api/v1", timeout=60) as client:
        runtime = client.get("/runtime")
        runtime.raise_for_status()
        if runtime.json()["mode"] != "deterministic_mock":
            raise RuntimeError("Memory smoke requires mock mode")
        seeded = client.post("/knowledge/seed")
        seeded.raise_for_status()
        assert len(seeded.json()) == 5

        def create_and_start():
            response = client.post("/incidents", json={"title": "RAG memory smoke",
                                                       "scenario": "high_cpu"})
            response.raise_for_status()
            incident_id = response.json()["incident"]["id"]
            started = client.post(f"/incidents/{incident_id}/start")
            started.raise_for_status()
            return started.json()["incident"]

        state = create_and_start()
        assert state["sources"] and state["diagnosis_sources"] and state["plan_sources"]
        response = client.post(f"/incidents/{state['id']}/approval", json={
            "approved": True, "plan_version": state["plan_version"],
        })
        response.raise_for_status()
        resolved = response.json()["incident"]
        assert resolved["status"] == "resolved" and resolved["memory_saved"]
        # This script runs outside the API process: read the durable SQLite file independently.
        episodes = EpisodeMemory(get_settings().data_dir / "episodes.sqlite3").relevant("high_cpu")
        assert any(item["id"] == f"episode:{state['id']}" for item in episodes)
        second = create_and_start()
        assert any(item["id"] == f"episode:{state['id']}" for item in second["memories"])
        assert any(source.startswith("episode:") for source in second["diagnosis_sources"])
        # End the second demo without another remediation attempt.
        rejected = client.post(f"/incidents/{second['id']}/approval", json={
            "approved": False, "plan_version": second["plan_version"],
        })
        rejected.raise_for_status()
        assert rejected.json()["incident"]["status"] == "rejected"
        print("PASS source-grounded diagnosis/plan, verified memory save, independent SQLite read,")
        print("PASS relevant episode retrieval in a new incident and rejection without remediation")


if __name__ == "__main__":
    main()
