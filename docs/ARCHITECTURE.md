# Single learner, online first
```mermaid
flowchart LR
 Browser --> Caddy
 Browser --> Access[Cloudflare Access, optional] --> Tunnel[Cloudflare Tunnel] --> Caddy
 Caddy --> Next
 Caddy --> FastAPI
 FastAPI --> PostgreSQL
 FastAPI --> Scheduler --> FSRS
 PostgreSQL --> Archive
```
Same-origin requests. Serialize learner mutations with a PostgreSQL advisory lock, plus card versions for stale clients. Keep extraction upstream of vocabulary import. Use soft deletion to retain audit records.

## Module map
FastAPI mounts the vocabulary, reviews, statistics_api and transfer routers. database.py owns the SQLAlchemy session and single-writer transaction boundary. SQL statements use bound values and controlled identifiers. scheduler.py owns the FSRS adapter, preference validation and day arithmetic. The frontend keeps review state local and invalidates shared TanStack Query data after successful writes. Caddy exposes only one origin. Tailwind utilities and CSS variables handle responsive layout and themes.

## Capacity
Library browsing returns 30 entries at a time. Queue ranking and activity aggregation run in PostgreSQL. They still scan large candidate sets. Benchmark those paths before relying on the target maximum dataset. JSON backup and export materialize records in memory. Prefer pg_dump for large collections.
