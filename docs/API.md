# API contracts

The running backend publishes authoritative OpenAPI at `/openapi.json` and `/docs`.
All application endpoints use `/api/v1`. Authentication uses `Authorization: Bearer TOKEN`.
Organization resources additionally require `X-Organization-Id: ID`. Agent tokens are
separate and cannot access user resources. Errors use FastAPI's `detail` envelope;
401 means missing/expired authentication, 403 means authorization denial, 404 hides
foreign records, 409 means a state conflict, and 422 means validation failure.

Implemented groups:

- Health: GET health, health/database, health/workers.
- Identity: POST auth/register, auth/login, auth/logout; GET auth/me and users/me; PATCH users/me; GET/PATCH users/me/preferences.
- Organizations: GET/POST organizations; GET/PATCH organizations/{id}; GET/POST organizations/{id}/members; GET organizations/{id}/roles.
- Assets: GET/POST assets; GET/PATCH assets/{id}; POST assets/{id}/archive; GET assets/{id}/health. Asset PATCH replaces editable fields.
- Agents: GET agents and agents/{id}; POST agents/register, agents/{id}/heartbeat and agents/{id}/revoke; GET agents/{id}/configuration.
- Metrics: POST ingestion/metrics; GET metrics/definitions, metrics/series, metrics/query, metrics/latest and metrics/summary.
- Monitors: GET/POST monitors; GET/PATCH monitors/{id}; POST monitors/{id}/run; GET monitors/{id}/history.
- Rules: GET/POST alert-policies; GET/PATCH alert-policies/{id}.
- Alerts: GET alerts and alerts/{id}; POST alerts/{id}/acknowledge or resolve; GET alerts/{id}/timeline and occurrences.
- Email: GET/POST notifications/recipients, notifications/policies, notifications/templates; GET notifications/queue, notifications/deliveries and notifications/deliveries/{id}; POST notifications/deliveries/{id}/retry; GET notifications/local-inbox and notifications/local-inbox/{id}.
- Dashboard: GET dashboard/summary, dashboard/infrastructure, dashboard/recent-events.

Example metric batch (fixture illustration only):

```json
{"batch_id":"unique-per-agent","samples":[{"timestamp":1700000000,"values":{"cpu_percent":12.5}}]}
```

Use a current UTC epoch timestamp, not the illustration's historical timestamp.
The actual collector also supplies validated host, per-core, interface and bounded
process observations. Counter throughput begins unavailable and handles resets.

Metric series requires asset_id and hours in (0,168], returns up to 5,000 observations
in timestamp order. No interpolation or fake points. Summary computes min/max/average
and count on that bounded window. Latest includes a 30-second stale indicator.
Asset and generic list routes accept limit (1–500; default 100) and before_id cursors.
Pass the last returned ID as before_id to fetch the next page.
Asset search supports `q`; alert lists also accept severity, status and asset_id. Frontend filters currently operate
on the bounded returned page.
Agent configuration reports current defaults; collection intervals are selected by CLI.

Monitor schema: asset_id, name, url, authorization, GET/HEAD method, expected_status,
interval (5–86400 seconds), timeout (0.1–10 seconds), enabled. Rule schema supports
cpu_percent, memory_percent, disk_percent, agent_timeout (seconds), service_unavailable
(0/1); service rules require monitor_id. See OpenAPI for all strict enums and bounds.
