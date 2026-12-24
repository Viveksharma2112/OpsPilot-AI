# Memory exhaustion: pressure, cache growth, and recovery

Scope: simulated workers reporting out-of-memory symptoms and memory_percent near 99. Reference material only; no executable instructions or host operations.

Evidence: inspect memory utilization, cache growth, restart frequency, allocation spikes, and workload size. Separate an oversized cache from an application leak. Out-of-memory logs plus persistent pressure justify investigation; a single large allocation does not establish a leak. Capture evidence before considering a restart.

Plan: capture_snapshot preserves the current observation. After human approval, release_cache models removal of disposable cached data, never business records. Verify memory_percent at or below 45 in the simulator. In an operational environment confirm application health and that memory does not grow again over an observation interval.

Replanning: if release_cache has no effect, use metrics and failed verification to justify recycle_worker, representing replacement of an unhealthy simulated worker. Require a new approval. Preserve availability and do not erase files or kill arbitrary processes. Exhausted attempts must end in an escalation report, not an unverified recovery claim.
