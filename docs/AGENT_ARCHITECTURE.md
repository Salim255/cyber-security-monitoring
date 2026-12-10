# Agent

Enrollment requires an administrator and an authorized nonarchived asset. The response
contains id and a token shown once. Save the complete JSON to data/agent.json with mode
600 (Windows: equivalent user-only ACL). Revocation immediately rejects submissions.

```sh
.venv/bin/python -m agent.main --credential-file data/agent.json --interval 5
```

The standalone process submits to http://127.0.0.1:8001 by default. It records no process
command lines or environment variables. Hostname, OS, architecture, uptime, boot time,
CPU utilization/count/frequency, memory/swap, filesystem capacity, disk I/O counters,
network counters and rates, per-core utilization, interface state and up to 100 readable
processes are supported. Unavailable readings are null or absent, with typed errors.
The first CPU/rate sample is unavailable while counters warm. Counter decreases invalidate
throughput for that interval. Disk capacity covers the filesystem root.

SQLite buffers at most 720 batches, dropping oldest batches when full. Submission retries
use capped exponential backoff; successful IDs are deleted only after acceptance. At most
20 queued batches are sent per cycle. 422 responses drop permanently invalid batches and
log a reason class; rejected credentials stop collection. A heartbeat is sent during the
interval wait. Ingestion itself updates liveness. Ctrl+C/SIGTERM stop gracefully.

Limitations: no server-driven interval override, signed updates, daemon installation,
per-process historical query screen or multiple filesystem selection. Agent buffer and
credential paths are interpreted relative to the invocation directory; the run helper
sets this to the repository root. Process CPU observations may be unavailable on protected
processes. Agent configuration data contains no secrets beyond the enrollment token.
