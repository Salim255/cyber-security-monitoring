# Security model

Normal operation needs an ordinary user. Only explicitly authorized local resources
are monitored. No command lines, environment variables, credentials, private messages,
or arbitrary user files are collected. Process names/PIDs/status/resource usage are
bounded to 100 readable processes per observation; protected processes report denial.

Passwords use Argon2id through argon2-cffi. Opaque random session tokens expire after
eight hours and are stored only as SHA-256 digests in SQLite. Logout deletes the session.
Browser tokens live in tab sessionStorage. The API uses Authorization headers rather
than cookies, so ambient cookie CSRF does not apply. There is no cross-origin CORS
allowance. Use the dev proxy or compiled same-origin frontend.

Every organization read and write verifies a membership using X-Organization-Id.
Owner and Administrator configure enrollment, monitors, recipients, notification
policies, templates and members. Security Analyst and Infrastructure Operator can
manage assets, rules and alert transitions. Viewer is read-only. Server checks are
mandatory regardless of client navigation. Agent credentials are random, hashed,
revocable, and grant only ingestion, self heartbeat and self configuration access.

HTTP monitor targets require a written authorization assertion and a specific asset.
Only HTTP to numeric 127.0.0.1 or ::1 with an explicit unprivileged port is supported.
Redirects and environment proxy discovery are disabled. DNS names and external targets
are rejected; HTTPS and arbitrary remote integrations are not enabled. The ordinary
administrator must authorize the precise local service; loopback alone does not imply
that a service is safe to inspect. Do not monitor credential-bearing local endpoints.

Ingestion is bounded to 256 KiB and 120 samples. Metric names, finite values,
percentages, timestamps and observation shapes are validated. Query pagination uses bounded before_id cursors. Queries cover at most
seven days and return at most 5,000 raw samples. Reads are scoped to the agent's asset
and organization. Batch IDs are unique per agent.

Email recipients reject header injection. User template text is never evaluated as
code; only three fixed placeholders are replaced. HTML bodies are escaped. External
SMTP is disabled. Local SMTP is restricted to numeric loopback and unprivileged ports.
No arbitrary outbox paths are supplied by clients. Files inherit the user's umask;
run with `umask 077` for private runtime directories. Never expose this development
server to untrusted networks.

Known hardening gaps: login throttling, password reset/change, automatic session
rotation, richer field-level permissions, audit coverage of every configuration
mutation, and full feature-table referential constraints. Local OS users with access
to the data directory can read monitoring and mail data; SQLite is not encrypted.
