"""Pure data transformations. No shell, filesystem, network, or real host access."""
from copy import deepcopy

from app.schemas.incident import Observation, Scenario, Task

SCENARIOS = {
    "high_cpu": ("cpu_percent", 98.0, 25.0, "CPU saturated by sample batch worker",
                 "throttle_worker", "rebalance_workers"),
    "memory_exhaustion": ("memory_percent", 99.0, 45.0, "Sample worker reports out of memory",
                          "release_cache", "recycle_worker"),
    "service_downtime": ("service_available", 0.0, 1.0, "Sample service health probe failed",
                         "restart_service", "restore_service_snapshot"),
    "disk_exhaustion": ("disk_percent", 99.0, 50.0, "Sample disk reports no space left",
                        "rotate_logs", "expand_simulated_volume"),
    "database_connections": ("connection_utilization", 100.0, 30.0,
                             "Sample database pool reports connection timeout",
                             "reset_pool", "resize_simulated_pool"),
}


def observe(scenario: Scenario) -> Observation:
    metric, unhealthy, _, log, *_ = SCENARIOS[scenario]
    return {"metrics": {metric: unhealthy}, "logs": [f"SIMULATED: {log}"]}


def healthy(scenario: Scenario, observation: Observation) -> bool:
    metric, _, target, *_ = SCENARIOS[scenario]
    value = observation["metrics"].get(metric)
    return value is not None and (value == target if metric == "service_available" else value <= target)


def validate_plan(scenario: Scenario, plan: list[Task]) -> None:
    _, _, _, _, primary, fallback = SCENARIOS[scenario]
    # Validate the entire plan before changing even simulated state.
    allowed = {"capture_snapshot", primary, fallback}
    if len(plan) != 2 or plan[0]["action"] != "capture_snapshot":
        raise ValueError("Invalid simulation plan")
    if any(task["action"] not in allowed for task in plan):
        raise ValueError("Action is not allowlisted for this scenario")
    if plan[1]["action"] not in {primary, fallback}:
        raise ValueError("Missing simulated remediation action")


def remediate(scenario: Scenario, observation: Observation, plan: list[Task],
              succeeds: bool) -> Observation:
    validate_plan(scenario, plan)
    metric, _, target, *_ = SCENARIOS[scenario]
    result = deepcopy(observation)
    if succeeds:
        result["metrics"][metric] = target
    result["logs"].append(
        f"SIMULATED: {plan[1]['action']} {'applied' if succeeds else 'had no effect'}"
    )
    return result
