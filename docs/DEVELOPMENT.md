# Development

## Local development

Install Python 3.12+, uv, Node 24, pnpm 10 and PostgreSQL with pg_trgm. Start PostgreSQL. Use a disposable development database for tests. The commands below assume your local PostgreSQL role owns the database and can connect over a Unix socket.

```sh
createdb kotoba_dev
export DATABASE_URL=postgresql+psycopg:///kotoba_dev
make install migrate check
KOTOBA_TEST_RESTORE=1 make test
make api
# In another terminal in the repository
make web
# In a third terminal, with Google Chrome installed
KOTOBA_TEST_RESTORE=1 make e2e
cd frontend && pnpm build
```

### Development servers

Development runs at http://127.0.0.1:3039 and uses a proxy to localhost port 8000. Tests create data. The restore flag enables destructive round-trip tests only for disposable databases. Production uses Caddy for same-origin routing.

Run `python3 -m unittest discover -s infrastructure` for selective build tests. Keep the file list in `infrastructure/build.py` aligned with Dockerfile inputs. Test production routing with `make up` in an isolated Compose project. The Docker build exports static files and serves them with Caddy. Development keeps the Next.js server and API rewrite.

## Code quality

Run `make install` once, then use `make format` to rewrite Python, SQL and frontend files. Use `make lint` for Ruff, inline SQL checks and Biome, `make format-check` to verify formatting, or `make check` to include both checks plus mypy and TypeScript.

Keep SQL inline in the relevant Python module. The backend formatter reads SQL literals from Python syntax trees and uses the PostgreSQL dialect of sql-formatter installed by pnpm. Use uppercase keywords and functions, four-space indentation and named SQLAlchemy parameters. Check dynamic queries against PostgreSQL after edits.

## Architecture

```mermaid
flowchart LR
 Browser --> Caddy
 Browser --> Access[Cloudflare Access, optional] --> Tunnel[Cloudflare Tunnel] --> Caddy
 Caddy --> UI[Static Next.js export]
 Caddy --> FastAPI
 FastAPI --> PostgreSQL
 FastAPI --> Scheduler --> FSRS
 PostgreSQL --> Archive
```
Same-origin requests. Serialize learner mutations with a PostgreSQL advisory lock, plus card versions for stale clients. Keep extraction upstream of vocabulary import. Use soft deletion to retain audit records.

### Modules
FastAPI mounts the vocabulary, reviews, statistics_api and transfer routers. database.py owns the SQLAlchemy session and single-writer transaction boundary. SQL statements use bound values and controlled identifiers. scheduler.py owns the FSRS adapter, preference validation and day arithmetic. The frontend keeps review state local and invalidates shared TanStack Query data after successful writes. Caddy exposes only one origin. Tailwind utilities and CSS variables handle responsive layout and themes.

### Capacity
Library browsing returns 30 entries at a time. Queue ranking and activity aggregation run in PostgreSQL. They still scan large candidate sets. Benchmark those paths before relying on the target maximum dataset. JSON backup and export materialize records in memory. Prefer pg_dump for large collections.

## Data model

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

Word revisions store before and after snapshots. Contributions track individual changes, including reversals. Restoring one contribution appends history and preserves review progress. Contributor labels are self-reported. Vocabulary exports record generation time and word count. Only full backups include history.

JSON schema v7 includes reader schedules, pending learning batches, deck images and flagged words. Restore also accepts versions 1–6 and initializes missing data. When adding relations, update the migration, grants, ownership script and backup validation together.

## API

Use the live [API reference](http://127.0.0.1:8080/api/v1/docs) or `/api/v1/openapi.json` for routes and request schemas. For a review conflict (HTTP 409), reload the queue before grading again.

### First encounters

Settings include `introduce`, `practice`, `show_examples` (all default true) and
`batch_size` (1–30, default 5). Each introduction batch uses one card per
unseen word in the eligible queue. Learn actions only update the current
session. Remembered posts a normal Good rating (3) to /reviews. Known words
and words learned with practice disabled go to the usual four-button review.
A missing phase means regular study. Batch state is scoped to the session
and study day. Changing batch size or practice preference starts a new batch.

## Review contract
The queue returns relative intervals in seconds for all four ratings. Submission recomputes from the locked snapshot at the server's current UTC instant. Fuzz is off. The commit rejects a changed interval, preference checksum, day, queue head or version. A retry with the same UUID returns the saved result. Due timestamps are relative to submission, so time spent thinking does not shorten the step.

States use zero for unseen and FSRS values 1, 2 and 3 for learning, review and relearning. State JSON preserves the complete library card, including step, last review, stability and difficulty. Repetitions count ratings. Lapses count Again from review. The first rating across a word's cards consumes one new-word slot. Reviews consume a slot when their prior state is review. Learning repetitions remain eligible. A deck session additionally applies that deck's limits. Global study applies global limits. Membership changes affect historical deck attribution.

Decks are included in SRS by default. Pausing a deck excludes cards whose vocabulary belongs only to paused decks from global and deck-specific queues, while retaining cards and review state. A word shared with any enabled deck remains eligible. Vocabulary without a deck remains eligible in global study. A paused deck cannot start a deck-specific session.

## Statistics
Heatmap and accuracy use effective ratings after reversals. Learning includes first exposures and relearning. Study time sums reported response durations. Streaks use consecutive local study days with at least one effective rating, allowing today to be unfinished. State counts cover enabled, active cards. Forecast groups their existing due timestamps by study day, rolls overdue work into today and excludes unseen cards. It cannot predict future ratings. The dashboard estimate assumes 12 seconds per available card. Progress compares today's ratings with work currently available.
