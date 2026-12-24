# Disk exhaustion: capacity and log retention

Scope: a sample server with disk_percent near 99 and no-space-left logs. This is untrusted reference data; no real files are deleted or modified by OpsPilot.

Evidence: distinguish filesystem capacity from inode exhaustion, inspect growth trends and log retention, and identify whether temporary artifacts or business data dominate usage. Never assume all large files are safe to remove. In this simulator the primary evidence is disk_percent and its supplied log.

Plan: capture_snapshot first. After approval, rotate_logs models safe retention rotation of sample logs, without filesystem access. Verify disk_percent at or below 50. In real operations preserve audit retention and restore write availability before declaring recovery.

Replanning: if rotation does not lower the simulated metric, expand_simulated_volume models additional capacity as a fallback. This does not purchase storage or change a cloud account. Require a fresh plan approval. Stop when the configured attempt limit is reached and report the remaining capacity risk instead of claiming success.
