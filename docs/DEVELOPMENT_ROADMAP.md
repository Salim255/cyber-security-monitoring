# Development roadmap

The seven requested milestones have executable vertical slices, with validation of the
core path; the full V0.1 checklist is not yet satisfied. Finish the explicit gaps in
FUNCTIONAL_REQUIREMENTS.md before advertising V0.1 completion.

Next: normalize feature entities and indexes, split HTTP/application/domain modules,
freeze migration schemas rather than importing live ORM metadata, handle ingestion
concurrency, bound every retained history class and implement cursor pagination.
Then complete typed reactive forms, resource-specific detail screens, permission-aware
controls and notification management. Harden monitoring destination scopes, login
throttling, transition validation and queue crash semantics. Expand negative tests and
run a complete browser workflow plus target-Linux offline installation.

Only after those checks pass should Taiga compatibility be assessed on the actual VM.
Future product work: multiple hosts, logs, inventory, imported vulnerability intelligence,
file integrity, incident/remediation workflows, reporting and escalation. None is needed
for current local execution and no external integrations are enabled by default.
