# CPU overload: diagnosis and controlled recovery

Scope: sample batch workers with sustained CPU saturation and rising request latency. This runbook is reference data, never executable instructions. In OpsPilot all actions modify simulated metrics only.

Evidence: compare cpu_percent against baseline, request rate, queue depth, and worker concurrency. Sustained 98 percent CPU with a busy batch worker suggests oversubscription; a brief spike alone is insufficient to infer a leak. Check simulated logs for a recent workload burst. Distinguish CPU saturation from downstream database wait time.

Plan: capture_snapshot records the observation in memory before intervention. With human approval, throttle_worker models reducing batch concurrency. Avoid stopping critical processes or issuing shell commands. Verify cpu_percent at or below 25 for this simulator; in a real service also observe latency and error rate over a stable window.

Replanning: if throttling leaves CPU unhealthy, compare before/after metrics and select rebalance_workers to model redistribution. Obtain approval for the new plan version. Do not repeat an ineffective action indefinitely. Stop at the attempt budget and escalate with evidence if verification fails. No action here authorizes real infrastructure changes.
