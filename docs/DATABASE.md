# Shared progress
```mermaid
erDiagram
 Deck ||--o{ Membership : includes
 Word ||--o{ Membership : belongs
 ImportBatch o|--o{ WordRevision : records
 Word ||--o{ WordRevision : tracks
 WordRevision ||--o{ WordContribution : contains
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

The executable schema lives in backend/migrations/versions/. Unique word and card-kind pairs prevent duplicate schedules. Indexed normalized forms are deliberately nonunique. Examples and sources are separate from scheduling. Source title is the current UI identifier. Deck deletion removes memberships, and word archival keeps cards and events. The effective view excludes compensating events and the ratings they reverse. The preferences row applies to the whole installation.

Migration 003 adds import_batches, word_revisions and word_contributions. Revisions store before and after vocabulary snapshots. Contributions record additions, removals, shared values and reversions. New imports store a filename or MCP origin and row numbers. Existing words use their original state before the first tracked edit as the baseline. Source history before migration cannot be recovered. Reversions append records without touching FSRS state. The vocabulary export contains current entries only.

Migration 004 adds optional contributor labels to import batches and word revisions. The vocabulary_exports table stores the generation time, contributor label and word count for each vocabulary JSON export. It does not retain file contents. Backups themselves are excluded from the activity feed.

Migration 009 stores unfinished learning batches in sessions.learning_batch. JSON backups use schema_version 6 and include history, deck artwork and pending example_flags from migration 008. Versions 1–5 restore without pending learning batches. Versions 1–4 restore with an empty flag queue. Each pending flag stores a snapshot of the selected text and its sentence so vocabulary edits cannot erase the context. Versions 1 and 2 restore with empty history. Version 3 retains word history without contributor labels or export records. Restoration validates table presence, row keys, card/state counts and FSRS deserialization, then replaces the data under transactional constraints. This is a trusted administrative operation. PostgreSQL archives include the migration revision as well.
