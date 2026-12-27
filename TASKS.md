# Implementation checklist
- [x] 0 — PRD, architecture, ER diagram and scheduler decisions
- [x] 1 — Locked environments, PostgreSQL migration and Compose
- [x] 2 — Deck and vocabulary CRUD, card generation, shared membership, archive
- [x] 3 — FSRS adapter, dynamic queue, transaction, versions, undo, sessions
- [x] 4 — Responsive app, standalone manifest, themes, library and review controls
- [x] 5 — Study statistics, preferences, CSV/JSON import, export and backups
- [x] 6 — Local checks, production build, Compose deployment and restart verification

## Verified locally
- Nine backend tests passed with PostgreSQL including transactional restore and competing submissions.
- Ruff, mypy and strict TypeScript checks passed. mypy uses its default checking mode.
- Six Playwright checks passed in desktop and phone-sized Chrome on isolated ARM64 Compose, including deck artwork persistence and reset.
- PostgreSQL restart retained three test words. Live deployment health and manual pg_dump archive listing passed.

## Outstanding validation and refinements
- [ ] Physical iPhone Safari installation, Pi 5 resource profiling, LAN TLS and device testing
- [ ] Load test 100k words and 1M events, optimize queue ranking, stream large exports
- [ ] Additional isolated component tests, network failure cases and accessibility testing
- [ ] Observe 24-hour backup cycle and rehearse native dump recovery on target hardware
- [ ] Rich source metadata UI and multiple readings grouped within a single entry

Future work includes cloze cards, text extraction, parameter optimization and offline sync.
