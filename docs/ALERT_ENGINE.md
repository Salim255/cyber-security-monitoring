# Deterministic alert engine

Metric rules evaluate genuine recent ingestion only (observations older than 30 seconds
are persisted but do not trigger resource alerts). CPU/memory/disk percentages support
>, >=, < and <=. A rule records consecutive breach start and last evaluation timestamps.
Evaluation duration requires continued observed breaches; gaps over 45 seconds reset
continuity. Missing measurements do not count as zero. Each rule has at most one active
alert; repeated breaches increment occurrences and add bounded-query occurrence records.

Agent timeout evaluates elapsed seconds since heartbeat. Service rules use checks for
the specified monitor only: 1 is unavailable, 0 is healthy. Use threshold >0 with a
service_unavailable rule. Recovery resolves an active alert and queues a recovery
notification. Recovery is a state transition rather than a separate configurable rule.
Manual acknowledgement/resolution records responsible user and UTC timestamp. A manually
resolved condition that continues breaching may create a new alert on the next evaluation.

Configure a safe test with a memory threshold >=0 or a controlled loopback HTTP service.
Never stress a VM to force a breach. Resource utilization is an operational observation,
not confirmation of a cyberattack.

Known limits: occurrence queries return the newest 500 shared record entries; no rollups,
no immutable dedicated transition table, no escalation. A rule update resets its breach
state; changing thresholds can be used to verify genuine recovery on a later observation.
