# Shared progress
```mermaid
erDiagram
 Deck ||--o{ Membership : includes
 Word ||--o{ Membership : belongs
 Word ||--o{ Meaning : defines
 Word ||--o{ Example : illustrates
 Word ||--o{ WordTag : has
 Tag ||--o{ WordTag : labels
 Word ||--o{ WordSource : references
 Source ||--o{ WordSource : identifies
 Word ||--o{ Card : generates
 Card ||--|| State : schedules
 Card ||--o{ Event : receives
 Session ||--o{ Event : groups
 Deck o|--o{ Session : scopes
```
Use UUIDs, UTC instants and JSONB for library snapshots and singleton preferences. Each reading can have its own entry. Never infer identity from spelling alone.

The executable schema lives in backend/migrations/versions/base.py. Unique word and card-kind pairs prevent duplicate schedules. Indexed normalized forms are deliberately nonunique. Examples and sources are separate from scheduling. Source title is the current UI identifier. Deck deletion removes memberships, and word archival keeps cards and events. The effective view excludes compensating events and the ratings they reverse. The preferences row applies to the whole installation.

JSON backups contain schema_version 2 (including deck artwork, with version 1 accepted on restore) and a data mapping keyed by all fourteen application table names. Restoration validates table presence, row keys, card/state counts and FSRS deserialization, then replaces the data under transactional constraints. This is a trusted administrative operation. PostgreSQL archives include the migration revision as well.
