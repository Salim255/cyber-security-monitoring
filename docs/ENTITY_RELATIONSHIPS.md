# Implemented relationships

```mermaid
erDiagram
    users ||--o{ sessions : authenticates
    users ||--o{ memberships : joins
    organizations ||--o{ memberships : contains
    organizations ||--o{ records : owns
    organizations ||--o{ agents : enrolls
    organizations ||--o{ metrics : isolates
    records ||--o{ agents : asset_reference
    records ||--o{ metrics : asset_reference
    agents ||--o{ batches : deduplicates
    users ||--o{ authentication_events : audits
```

Within typed records, an asset is referenced by a monitor or alert policy. A monitor
has check records. An alert policy generates alerts; alerts carry transition timelines
and have occurrence records. Notification policies select an authorized recipient and
optional template. Deliveries reference alerts and contain persistent attempts; MIME
files use the delivery ID. Local SMTP receipts correlate using a delivery header and
recipient. These logical JSON relationships are validated by services, not SQLite FKs.
