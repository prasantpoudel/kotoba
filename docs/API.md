# API v1
Interactive contracts at /api/v1/docs and schema at /api/v1/openapi.json. All routes below use /api/v1. Errors include detail. A 409 on review means reload and check current state before grading.

| Resource | Operations |
| --- | --- |
| /lineage | GET newest activity first. Optional q, kind and zero-based page. Returns up to 20 records. |
| /lineage/{id} | GET changes for a batch or a revision, optionally filtered by word or reading with q. Supports page. |
| /lineage/{id}/baseline | GET earliest available values for a pre-tracking word ID |
| /health | GET checks PostgreSQL |
| /vocabulary | GET page (zero-based, 30 rows), q, deck, tag, level, state. POST a word |
| /vocabulary/{id} | GET, PUT, PATCH (replace supplied non-null vocabulary fields, preserving decks, sources and card kinds), DELETE (archive) |
| /vocabulary/{id}/history | GET baseline and revisions, newest first, with contribution IDs and batch details |
| /vocabulary/{id}/revert | POST revision ID as `revision`, newest revision ID as `latest`, and optional `contribution` ID. Preview by default. Repeat with `confirm: true` to apply. Stale previews return 409. |
| /bulk | POST word ids, decks and tags |
| /decks | GET or POST. PUT and DELETE by id |
| /cards/{id}/{action} | POST suspend, resume or bury |
| /sessions | POST with optional deck. POST /sessions/{id}/finish to close |
| /due | GET with session for prompt, interval previews in seconds, show_examples and optional phase and batch for new words |
| /learn | POST session, card, token, batch step as step and action. Use known, learned or later during learn and forgot or almost during practice. Returns the new step. Stale actions return 409. |
| /due/cards | GET queue totals and ordered preview, optional deck and limit (1–30). Does not start a session |
| /reviews | POST session, card, version, token, interval, rating, duration in ms and unique key. Reuse the key for retries |
| /undo | POST with session query |
| /statistics | GET days and optional deck |
| /settings | GET or PUT full preferences |
| /flags | POST session, example_id and selection from the Japanese text. GET pending flags, optional example_id and zero-based page of 50. |
| /flags/{id} | DELETE a pending selection |
| /flags/{id}/resolve | POST deck and entry to merge one word and clear the flag atomically on success |
| /imports/add | POST an exact existing deck name in `deck` and 1–100 words in `entries`. Uses merge mode. |
| /imports/preview and /imports/confirm | POST format, content, optional filename and mode (default merge) |
| /export and /backup | GET JSON downloads |
| /restore | POST trusted v1 through v6 archive |

Merge adds unique list values and fills empty metadata. Meanings ignore case and surrounding whitespace. Example comparisons use Japanese, translation and reading. Each confirmed import gets a `batch_id`. A word-level import revert covers all matching rows for that word in the batch. Reverting a source keeps values supported by another source and later edits. The word, its final meaning, and all review cards are protected against removal.

Skip mode inserts new spelling and reading pairs, links unique matches to missing decks, and skips existing memberships. Ambiguous matches are counted as failed and left untouched. Confirmation and addition return row counts for `received`, `inserted`, `updated`, `linked_to_deck`, `skipped` and `failed`, plus one-based `ambiguous_rows`. The legacy `saved` count includes inserts and updates only. Validation errors reject the whole request.


The optional `X-Kotoba-Actor` header contains a percent-encoded contributor label (up to 80 characters). Treat it as self-reported metadata only. Vocabulary export requests log the number of generated words and timestamp. Full backup requests do not create activity.

## First encounters

Settings include `introduce`, `practice`, `show_examples` (all default true) and
`batch_size` (1–30, default 5). Each introduction batch uses one card per
unseen word in the eligible queue. Learn actions only update the current
session. Remembered posts a normal Good rating (3) to /reviews. Known words
and words learned with practice disabled go to the usual four-button review.
A missing phase means regular study. Batch state is scoped to the session
and study day. Changing batch size or practice preference starts a new batch.
