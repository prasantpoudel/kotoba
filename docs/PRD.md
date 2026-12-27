# Project: Kotoba — Personal Japanese SRS Learning System

## 1. Project Overview

Build a production-quality, self-hosted Japanese vocabulary learning
application using the FSRS (Free Spaced Repetition Scheduler) algorithm.

Learners can practice technical terms, kanji readings and English meanings.
Example study goals include JLPT vocabulary and Japanese IT certifications.
Future versions may support vocabulary extraction from study materials.

## 2. Product Principles

- Personal-use application.
- Single-user architecture initially.
- Self-hosted on Raspberry Pi 5.
- Mobile-first responsive web application.
- Installable PWA for iPhone.
- No mandatory external APIs.
- No SaaS functionality.
- No subscription or payment system.
- No unnecessary infrastructure.
- No AI dependency for core functionality.
- Modular architecture that supports future expansion.
- Prioritize learning experience, maintainability and data integrity.

## 3. Technology Stack

### Backend

- Python 3.12+
- FastAPI
- SQLAlchemy 2.0
- PostgreSQL
- Alembic
- Pydantic v2
- uv package manager
- Official Python FSRS implementation (py-fsrs)
- pytest
- Ruff
- mypy

### Frontend

- Next.js App Router
- TypeScript with strict mode
- Tailwind CSS
- shadcn/ui where appropriate
- TanStack Query
- React Hook Form
- Zod
- Lucide icons
- Recharts
- pnpm

### Infrastructure

- Docker
- Docker Compose
- Caddy reverse proxy
- ARM64-compatible deployment
- PostgreSQL persistent volumes
- Automated database backups

Use compatible stable versions and lock dependencies.

## 4. Architecture

Implement a modular monolith.

Keep business logic independent of HTTP routing, database access
and frontend presentation.

The SRS scheduler must be isolated behind an interface so that the
underlying scheduling algorithm can be replaced in the future.

Implement the following backend modules:

- Vocabulary
- Decks
- Cards
- Scheduling
- Reviews
- Study sessions
- Statistics
- Imports
- Exports
- Settings
- Sources

Each module should have clear responsibilities and boundaries.

Use repository patterns where they provide meaningful separation.
Avoid unnecessary abstractions and boilerplate.

## 5. Suggested Repository Structure

kotoba/
├── backend/
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── alembic.ini
│   ├── migrations/
│   ├── src/
│   │   ├── main.py
│   │   ├── core/
│   │   ├── database/
│   │   ├── vocabulary/
│   │   ├── decks/
│   │   ├── cards/
│   │   ├── scheduler/
│   │   ├── reviews/
│   │   ├── sessions/
│   │   ├── statistics/
│   │   ├── imports/
│   │   ├── exports/
│   │   └── settings/
│   ├── tests/
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   ├── hooks/
│   │   ├── lib/
│   │   └── types/
│   ├── public/
│   ├── package.json
│   └── Dockerfile
├── infrastructure/
│   ├── Caddyfile
│   └── backup/
├── docs/
│   ├── PRD.md
│   ├── ARCHITECTURE.md
│   ├── DATABASE.md
│   ├── API.md
│   ├── SRS.md
│   └── DEPLOYMENT.md
├── scripts/
├── compose.yaml
├── .env.example
├── Makefile
└── README.md

For the Python backend, I prefer direct modules under src/
without another nested project-name directory.

Configure uv and Python imports correctly for this structure.

## 6. Database Design

Design a normalized PostgreSQL database.

Use UUID primary keys, foreign keys, appropriate indexes,
database constraints and timezone-aware timestamps.

Store timestamps in UTC and calculate study days using
the configured user timezone.

### Vocabulary

- id
- word
- reading
- normalized_word
- normalized_reading
- part_of_speech
- jlpt_level
- notes
- created_at
- updated_at

Support multiple readings and meanings.

Avoid incorrectly merging homographs.

### Meanings

- id
- vocabulary_id
- language
- definition
- display_order

### Examples

- id
- vocabulary_id
- japanese_sentence
- english_translation
- reading
- source_id
- created_at

### Decks

- id
- name
- description
- color
- daily_new_limit
- daily_review_limit
- created_at
- updated_at

### Deck Vocabulary

Many-to-many relationship between decks and vocabulary.

The same vocabulary can belong to multiple decks without
duplicating its learning progress.

### Tags

Support reusable tags and many-to-many vocabulary relationships.

### Cards

- id
- vocabulary_id
- card_type
- suspended
- buried_until
- created_at
- updated_at

Maintain a unique constraint on vocabulary_id and card_type.

### SRS State

- card_id
- state
- stability
- difficulty
- due_at
- last_review
- learning_step
- repetitions
- lapses
- scheduler_version
- version

Ensure the schema preserves all information required by the
selected FSRS library for accurate scheduling and serialization.

### Review Logs

- id
- card_id
- session_id
- rating
- reviewed_at
- response_duration_ms
- previous_state
- next_state
- scheduler_version
- idempotency_key

Maintain an append-only review history.

Support undo through a compensating event or equivalent
auditable mechanism.

### Study Sessions

- id
- started_at
- completed_at
- deck_id
- session_type
- status

### Sources

- id
- source_type
- title
- url
- metadata
- created_at

### Vocabulary Sources

- vocabulary_id
- source_id
- frequency
- context

### Settings

Store configurable study preferences and scheduler parameters.

Create Alembic migrations for all database changes.

Document the final database architecture using Mermaid ER diagrams.

## 7. Vocabulary Management

Implement complete vocabulary CRUD functionality.

A vocabulary entry must support:

- Japanese word
- Hiragana or katakana reading
- Multiple English meanings
- Part of speech
- JLPT level
- Example sentences
- English translations
- Personal notes
- Multiple decks
- Tags
- Source references

Features:

- Quick-add vocabulary modal
- Full vocabulary editor
- Search by Japanese word, reading or English meaning
- Filter by deck, tag, JLPT level and learning state
- Bulk selection
- Bulk deck assignment
- Bulk tag assignment
- Duplicate detection
- Pagination
- Suspend and resume cards

Adding vocabulary must be fast and convenient on mobile.

Do not require users to complete optional fields.

## 8. Flashcard Types

One vocabulary entry can generate multiple independent cards.

### Recognition

Front:
認証

Back:
にんしょう
Authentication

### Reading

Front:
認証

Back:
にんしょう

### Production

Front:
Authentication

Back:
認証
にんしょう

### Sentence Cloze

Front:
ユーザーの（　）を行う。

Back:
認証

Implement recognition, reading and production for the MVP.

Design for sentence cloze support in a subsequent phase.

Allow users to choose enabled card types.

Each card must maintain independent SRS scheduling.

Default to recognition cards.

## 9. FSRS Scheduling Engine

Use the maintained Python FSRS library.

Do not implement an approximate FSRS algorithm from scratch.

Verify the installed library's actual API and supported parameters.

Support four ratings:

1. Again
2. Hard
3. Good
4. Easy

Support lifecycle states:

- New
- Learning
- Review
- Relearning

Default settings:

- Desired retention: 0.90
- Daily new vocabulary: 15
- Daily review limit: 150
- Timezone: Asia/Tokyo
- Study day reset: 04:00
- Sibling burying: enabled

Allow configuration of:

- Desired retention
- Learning steps
- Relearning steps
- Maximum interval
- Daily limits
- Sibling burying
- Enabled card types
- Scheduler parameters

Implement:

- Accurate next-review timestamps
- Stability and difficulty tracking
- Retrievability calculation
- Interval previews for each rating
- Relearning after failed recall
- Overdue review handling
- New card limits
- Sibling burying
- Suspend and resume
- Undo last rating

The interval shown on the rating button must match the committed
schedule. Handle scheduler fuzzing appropriately.

Review submission must be transactional.

Within a single database transaction:

1. Load and lock the current scheduling state.
2. Validate the submission and state version.
3. Calculate the next FSRS state.
4. Append a review history record.
5. Persist the updated scheduling state.
6. Commit the transaction.

Prevent double submissions and duplicate reviews caused by network
retries or multiple browser tabs.

Inject the clock for deterministic testing.

## 10. Study Queue

Build a dynamic study queue with the following priorities:

1. Due learning and relearning cards.
2. Overdue review cards.
3. Other due review cards.
4. New vocabulary within configured limits.

Requirements:

- Avoid duplicate cards across decks.
- Respect sibling burying.
- Count newly introduced vocabulary separately from card reviews.
- Ensure failed cards return when their learning step becomes due.
- Support deck-specific and global study sessions.
- Support session resumption.
- Display the next scheduled review time when the queue is empty.
- Handle timezone and day-boundary transitions correctly.

Do not permanently precompute future queues.

## 11. User Interface and Design

Create a polished, intentional application that feels like a
professionally designed Japanese learning product.

Avoid generic AI-generated dashboard aesthetics.

### Design direction

- Minimalist Japanese editorial design
- Calm and distraction-free
- Dark and light themes
- Strong typography
- Generous whitespace
- Clear information hierarchy
- Restrained use of colors
- Subtle borders
- Minimal shadows
- No excessive gradients
- No decorative clutter
- No unnecessary cards inside cards

### Typography

- English: Geist or Inter
- Japanese: Noto Sans JP
- Large, highly readable Japanese flashcard typography

Bundle fonts locally where practical.

### Navigation

Desktop:
- Collapsible left sidebar
- Main content area
- Contextual actions

Mobile:
- Bottom navigation
- Thumb-friendly controls
- Safe-area support for iPhone
- Full-screen review experience

Navigation items:

- Today
- Study
- Decks
- Vocabulary
- Statistics
- Settings

## 12. Dashboard

Display:

- Greeting and current date
- Due reviews
- New vocabulary available
- Learning and relearning cards
- Daily progress
- Current streak
- Review accuracy
- Estimated study time
- Seven-day review forecast
- Deck progress
- Primary Start Review action

Keep the dashboard actionable and visually clean.

Use actual database values.

Do not populate production screens with fake statistics.

## 13. Review Screen

This is the most important screen.

### Before revealing the answer

Display:

- Deck name
- Session progress
- Remaining card count
- Large Japanese word
- Optional example sentence
- Show Answer button

Do not reveal the reading or English meaning prematurely.

### After revealing the answer

Display:

- Japanese word
- Reading
- English meanings
- Part of speech
- Example sentence
- Translation
- Personal notes
- Four rating buttons
- Predicted next interval for each rating

Rating buttons:

- Again: Red
- Hard: Amber
- Good: Green
- Easy: Blue

Use accessible, muted colors.

### Keyboard shortcuts

- Space: Reveal answer
- 1: Again
- 2: Hard
- 3: Good
- 4: Easy
- Z: Undo
- E: Edit vocabulary

Disable shortcuts while typing in editable fields.

### Additional functionality

- Edit current vocabulary without losing session position
- Suspend current card
- Bury current card until tomorrow
- Undo previous rating
- Exit and resume session
- Session completion summary

Prevent accidental double ratings on mobile.

## 14. Statistics

Implement:

- Daily review count
- Daily new vocabulary count
- Current streak
- Longest streak
- Study time
- Review accuracy
- Rating distribution
- Vocabulary learning state distribution
- Review activity heatmap
- Upcoming review forecast
- Difficult vocabulary list
- Frequently forgotten cards
- Per-deck statistics

Include date range filters.

Document metric definitions clearly.

Distinguish learning-stage accuracy from mature-card retention.

Calculate statistics from actual review history and scheduling state.

## 15. Import and Export

Support CSV and JSON import.

Example JSON:

[
  {
    "word": "認証",
    "reading": "にんしょう",
    "meanings": ["Authentication"],
    "part_of_speech": "noun",
    "jlpt_level": null,
    "decks": ["FE", "SG"],
    "tags": ["security", "authentication"],
    "examples": [
      {
        "japanese": "ユーザー認証が必要です。",
        "english": "User authentication is required."
      }
    ]
  }
]

Import workflow:

1. Upload file.
2. Parse and validate.
3. Preview entries.
4. Identify duplicates.
5. Choose skip, merge or update.
6. Confirm import.
7. Display import results and errors.

Never silently overwrite existing learning history.

Provide:

- Downloadable CSV template
- Example JSON file
- Vocabulary export
- Full application backup
- Full backup restoration
- Versioned backup schema
- Validation before restore

Backup must preserve review history, decks, settings, vocabulary
and FSRS scheduling state.

## 16. API Design

Expose a versioned REST API under /api/v1.

Include endpoints for:

- Vocabulary CRUD
- Deck CRUD
- Card management
- Study sessions
- Due cards
- Rating previews
- Review submission
- Review undo
- Statistics
- Settings
- Import preview
- Import confirmation
- Export
- Backup and restore
- Health checks

Generate OpenAPI documentation using FastAPI.

Use consistent error responses, pagination and validation.

Generate or maintain typed frontend API contracts.

## 17. Security and Privacy

This is a personal application.

Do not build public user registration or multi-tenant functionality.

Default deployment must be restricted to trusted local access.

- Keep PostgreSQL private.
- Do not expose database ports publicly.
- Use environment variables for secrets.
- Provide optional single-user access protection.
- Validate imports and file sizes.
- Sanitize user-controlled content.
- Configure secure CORS and origin settings.
- Do not log sensitive vocabulary content unnecessarily.
- Do not transmit personal data to external services.
- Document secure remote access options.

## 18. Performance and Reliability

Design for at least:

- 100,000 vocabulary entries
- 300,000 flashcards
- 1 million review history records

Use efficient database queries and appropriate indexes.

Avoid loading entire decks into memory.

Implement:

- Server-side pagination
- Indexed due-card queries
- Transactional review processing
- Optimistic concurrency control
- Graceful API failure handling
- Database connection pooling
- Consistent error handling

Keep resource usage suitable for Raspberry Pi 5.

Do not introduce Redis, Celery, Kubernetes, microservices or
additional infrastructure unless justified by an actual requirement.

## 19. Testing

Implement comprehensive automated tests.

### Backend

- Vocabulary CRUD
- Duplicate handling
- Multiple decks sharing vocabulary
- Independent card schedules
- FSRS state transitions
- Interval previews
- Daily limits
- Overdue cards
- Learning and relearning steps
- Sibling burying
- Undo review
- Concurrent review submissions
- Idempotency
- Timezone boundaries
- Import validation
- Backup and restore
- Statistics correctness

Use PostgreSQL integration tests for database-specific behavior.

### Frontend

- Component tests
- Review workflow
- Keyboard shortcuts
- Form validation
- Mobile navigation
- Empty states
- Loading states
- API error states

### End-to-end

Use Playwright to test:

1. Create a deck.
2. Add vocabulary.
3. Start a review session.
4. Reveal the answer.
5. Rate the card.
6. Verify the next schedule.
7. Refresh and verify persistence.
8. Undo a review.
9. Import vocabulary.
10. Export and restore a backup.

Test desktop and mobile viewport sizes.

## 20. Deployment

Provide Docker Compose configuration for:

- Frontend
- Backend
- PostgreSQL
- Caddy

Ensure ARM64 compatibility for Raspberry Pi 5.

Provide commands for:

- Installing dependencies
- Starting development
- Running tests
- Running migrations
- Starting production
- Creating backups
- Restoring backups
- Checking application health

Include .env.example and detailed README instructions.

A fresh installation should be straightforward using:

cp .env.example .env
docker compose up -d --build

Document required environment configuration.

Support development on macOS Apple Silicon.

## 21. Future Features — Design for Compatibility

Do not implement these features in the first version.

Keep the architecture compatible with:

- FE and SG examination question extraction
- PDF vocabulary extraction
- JLPT learning materials
- SudachiPy tokenization
- JMdict integration
- Japanese news article reading
- Vocabulary frequency analysis
- AI-generated contextual explanations
- Automatic example sentence generation
- FSRS parameter optimization
- Offline review synchronization
- Anki import
- Examination practice mode
- Japanese comprehension diagnostics

The core SRS must remain independent of these integrations.

## 22. Development Execution Plan

Work through the following phases in order.

### Phase 0 — Architecture and planning

- Inspect the existing repository.
- Create PRD.md.
- Create ARCHITECTURE.md.
- Create DATABASE.md.
- Create SRS.md.
- Create implementation task checklist.
- Include Mermaid architecture and database diagrams.
- Document assumptions and technical decisions.

### Phase 1 — Foundation

- Initialize backend and frontend.
- Configure development tooling.
- Configure database and migrations.
- Implement core database models.
- Set up Docker Compose.

### Phase 2 — Vocabulary and decks

- Implement vocabulary management.
- Implement deck management.
- Implement card generation.
- Add automated tests.

### Phase 3 — SRS engine

- Integrate FSRS.
- Implement scheduling.
- Implement review queues.
- Implement review history.
- Implement undo and concurrency handling.
- Verify scheduler behavior with automated tests.

### Phase 4 — Frontend

- Build the design system.
- Build responsive navigation.
- Implement dashboard.
- Implement vocabulary management.
- Implement deck management.
- Implement complete review experience.

### Phase 5 — Data and analytics

- Implement statistics.
- Implement import and export.
- Implement backup and restoration.
- Implement settings.

### Phase 6 — Quality and deployment

- Run all tests.
- Run linting and type checking.
- Run production builds.
- Test desktop and mobile layouts.
- Verify Docker deployment.
- Complete documentation.
- Resolve discovered bugs.

## 23. Coding Standards

- Write readable, maintainable code.
- Use meaningful variable and function names.
- Keep functions focused.
- Use Python type annotations.
- Use strict TypeScript.
- Avoid unnecessary dependencies.
- Avoid giant files and monolithic components.
- Keep business logic out of presentation components.
- Avoid duplicating FSRS logic on the frontend.
- Document important architectural decisions.
- Keep migrations reproducible.
- Never hardcode secrets.
- Never fabricate test results.
- No placeholder functionality in completed features.
- No fake API responses in production.

## 24. Definition of Done

The MVP is complete when a learner can:

- Deploy the application locally.
- Open it on desktop and mobile browsers.
- Create FE, SG and JLPT N2 decks.
- Add Japanese vocabulary manually.
- Bulk import vocabulary from JSON and CSV.
- Generate independent recognition and reading cards.
- Review cards using real FSRS scheduling.
- Resume interrupted study sessions.
- Track actual learning statistics.
- Edit vocabulary without losing progress.
- Export and restore all learning data.
- Restart the application without losing data.
