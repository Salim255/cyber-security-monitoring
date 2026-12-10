# Notifications

An administrator explicitly authorizes a recipient, then creates a policy with
recipient_id and severity list. An optional template_id chooses a reusable plain-text
template. Fixed placeholders {name}, {severity}, {event} are replaced; HTML is escaped
and wrapped as the alternative part. No executable template engine is used.

Alert open and recovery transitions create durable delivery records in the same SQLite
transaction as the alert. A leased background scheduler processes the queue. Actual
EmailMessage MIME contains text/plain and text/html. Each delivery tracks timestamped
attempts, next retry time and final local status. Five failed attempts exhaust retries;
backoff is min(3600, 5*2^attempts) seconds. Eligible failed/retry records can be retried.
Outbox writes use a temporary file followed by atomic replacement.

Transport configuration is environment-only and takes effect on restart:

- EMAIL_TRANSPORT=local_outbox (default): data/outbox/{delivery_id}.eml; status stored_locally.
- EMAIL_TRANSPORT=local_smtp: LOCAL_SMTP_HOST defaults 127.0.0.1, LOCAL_SMTP_PORT defaults 1025; status accepted_by_local_smtp. Only numeric loopback and unprivileged ports are allowed.
- External SMTP is not implemented and is rejected rather than silently enabled.

Start the non-relaying development sink using scripts/run.py smtp. It stores original
messages plus sender/recipient/subject/receipt metadata in data/smtp-inbox. The authorized
inbox-detail API returns generated MIME and, when matched, received MIME and an explicit
received_by_local_test_inbox flag. Outbox existence never claims SMTP receipt or external
delivery. SMTP is at-least-once after crashes; exactly-once delivery is not claimed.

Current UI covers policies, recipient creation, queue/history, MIME inspection and template
preview. Transport settings are documented and displayed, not editable through the UI.
Processing is persisted before I/O, and interrupted claims are recovered by the next lease
owner. The local sink deduplicates Message-ID values; no separate delivery-attempt SQL
table exists yet. SMTP acceptance outside this sink remains at-least-once.
