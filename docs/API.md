# API v1
Interactive contracts at /api/v1/docs and schema at /api/v1/openapi.json. All routes below use /api/v1. Errors include detail. A 409 on review means reload and check current state before grading.

| Resource | Operations |
| --- | --- |
| /health | GET checks PostgreSQL |
| /vocabulary | GET page (zero-based, 30 rows), q, deck, tag, level, state. POST a word |
| /vocabulary/{id} | GET, PUT, PATCH (replace supplied non-null vocabulary fields, preserving decks, sources and card kinds), DELETE (archive) |
| /bulk | POST word ids, decks and tags |
| /decks | GET or POST. PUT and DELETE by id |
| /cards/{id}/{action} | POST suspend, resume or bury |
| /sessions | POST with optional deck. POST /sessions/{id}/finish to close |
| /due | GET with session for prompt and interval previews in seconds |
| /due/cards | GET queue totals and ordered preview, optional deck and limit (1–30). Does not start a session |
| /reviews | POST session, card, version, token, interval, rating, duration in ms and unique key. Reuse the key for retries |
| /undo | POST with session query |
| /statistics | GET days and optional deck |
| /settings | GET or PUT full preferences |
| /imports/add | POST an exact existing deck name in `deck` and 1–100 words in `entries`. Uses skip mode. |
| /imports/preview and /imports/confirm | POST format, content and mode |
| /export and /backup | GET JSON downloads |
| /restore | POST trusted v1 or v2 archive |


Skip mode inserts new spelling and reading pairs, links unique matches to missing decks, and skips existing memberships. Ambiguous matches are counted as failed and left untouched. Confirmation and addition return row counts for `received`, `inserted`, `updated`, `linked_to_deck`, `skipped` and `failed`, plus one-based `ambiguous_rows`. The legacy `saved` count includes inserts and updates only. Validation errors reject the whole request.
