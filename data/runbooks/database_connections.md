# Database connection failures: exhausted connection pools

Scope: a simulated database client pool with connection_utilization at 100 and timeout logs. No real database connection or credentials are used.

Evidence: compare active connections, pool limits, wait duration, query latency, and leaked connection symptoms. Differentiate pool exhaustion from authentication failure, network failure, or server unavailability. Do not put connection strings or credentials into incident knowledge. Connection timeout alone does not prove that increasing limits is safe.

Plan: capture_snapshot preserves pool symptoms. With human approval, reset_pool models releasing stale sample connections. Verify connection_utilization at or below 30. A production investigation would also check transaction health and database limits; the simulator uses numeric evidence only.

Replanning: if resetting the sample pool is ineffective, resize_simulated_pool models a bounded pool adjustment after reviewing evidence. It does not change PostgreSQL or instantiate a real client. Request fresh approval for the revised plan. Stop after bounded attempts, and report unresolved connectivity with no false verified-resolution memory.
