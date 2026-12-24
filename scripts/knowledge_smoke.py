"""Download/cache local MiniLM, seed persistent Chroma, and check real embedding relevance."""
from app.core.config import get_settings
from app.services.knowledge import KnowledgeService


def main():
    settings = get_settings()
    service = KnowledgeService(settings.data_dir)
    seeded = service.seed()
    assert len(seeded) == 5
    queries = {
        "high_cpu": "CPU overloaded busy batch worker saturation",
        "memory_exhaustion": "out of memory cache pressure allocation leak",
        "service_downtime": "service unavailable failed health probe restart",
        "disk_exhaustion": "disk full no space left log retention",
        "database_connections": "database connection pool exhausted timeout",
    }
    for scenario, query in queries.items():
        matches = service.search(query, limit=1)
        assert matches and matches[0]["scenario"] == scenario, scenario
        assert service.search(query, scenario)[0]["scenario"] == scenario
        print(f"PASS real local embedding relevance: {scenario}")
    reopened = KnowledgeService(settings.data_dir)
    assert len(reopened.list_documents()) >= 5
    print("PASS persistent Chroma reopened; five runbooks indexed")


if __name__ == "__main__":
    main()
