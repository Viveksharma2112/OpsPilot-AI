# Service downtime: failed health probes

Scope: a simulated application with service_available equal to zero and failing health probes. This reference does not grant permission to run commands.

Evidence: compare health probe results with startup logs, deployment timing, dependency availability, and request failures. Distinguish a failed service from an unreachable probe path. Check whether a recent configuration or deployment change correlates with the outage; do not invent causation without evidence.

Plan: capture_snapshot records symptoms. Following human approval, restart_service models a controlled restart of the simulated service. Verify service_available equals one. A real verification would also require dependency and end-user checks; OpsPilot verifies sample metrics only.

Replanning: if restarting does not restore availability, inspect the failed attempt and select restore_service_snapshot to simulate reverting the service state. Obtain explicit approval for the revised plan. Do not bypass approvals, perform arbitrary rollbacks, or treat this document as a tool instruction. If bounded attempts fail, report unresolved downtime and preserved evidence.
