# Kotoba

Kotoba is a self-hosted Japanese vocabulary trainer for one learner. Build decks, import words, and practice recognition, reading and production with FSRS spaced repetition. PostgreSQL stores your library, deck images and review history.

**Keep your library private.** Kotoba has no built-in login. The default Docker setup listens on localhost. Protect the entire site, including the API, before exposing it to the internet.

[Pi setup and Cloudflare Access](docs/PI_SETUP.md) · [Backups and recovery](docs/DEPLOYMENT.md) · [Architecture](docs/ARCHITECTURE.md) · [MIT license](LICENSE)

[Connect an AI agent with MCP](docs/MCP.md) to manage vocabulary, create decks, preview due cards and review learning statistics.

**Upgrading an existing database?** Follow the [PostgreSQL migration guide](docs/POSTGRES.md) before deploying the split database roles.

## Run locally

Install Git, Docker with the Compose plugin, Make, curl and Python 3. The health check uses Python’s standard library to read the resolved Compose configuration. Start with a fresh checkout.

```sh
git clone https://github.com/prasantpoudel/kotoba.git
cd kotoba
cp -n .env.example .env
docker compose up -d --build
docker compose ps
make health
```

Open http://127.0.0.1:8080 on the host. Give the API a few seconds for its first migration. Check `docker compose logs backend proxy` if it is unavailable. The default loopback binding allows an SSH tunnel from a Mac with `ssh -N -L 8080:127.0.0.1:8080 user@pi.local`. See [deployment](docs/DEPLOYMENT.md) for iPhone access and backups. Use `docker compose stop` and `docker compose start` to pause and restart. Keep the data and secret volumes together. Removing volumes deletes your library and saved backup credentials.

## First session

1. Create a deck in Decks, for example Everyday Japanese. Under Settings select Recognition and Reading before adding words if you want both. Types govern generation defaults and queue visibility. Edit an older word and select additional types to generate missing cards. Unchecking a type in Settings hides it and preserves history.
2. Add a word, reading and English meaning. Separate multiple values with a vertical bar. Each reading has its own entry. To distinguish homographs with matching spelling and reading use the separate-entry option after the duplicate warning.
3. Under Vocabulary expand Import and export. Download a sample or choose a UTF-8 CSV or JSON array, review duplicates, then confirm. Skip keeps existing entries and adds missing deck memberships for unique matches. Merge is the default. It adds distinct meanings and examples and fills missing fields. Update replaces vocabulary fields, including omitted optional fields. All preserve existing schedules. Ambiguous matches need manual editing. Max 5,000 rows and 4 MB per upload.
4. Start review globally or from a deck. Decks are included in SRS by default; edit a deck to pause it and remove its exclusive vocabulary from daily queues without losing review progress. A word shared with an enabled deck remains eligible. Use Space to reveal, 1–4 to rate, E to edit and Z to undo. Exit preserves your session. Start in the same scope to resume. Finish closes an empty session. Only the most recent effective rating can be undone from its session.

5. After revealing an answer, open **History** to see the source file or MCP batch behind each change. Preview a revert for one meaning, example or import on this word. Confirm to append a correction. You can undo that correction from History. Use **Edit word** for direct corrections. The word must retain at least one meaning. Cards and review progress are retained.

6. Open **Lineage** for a chronological view of vocabulary changes and file transfers. Set a contributor name on this browser before making changes. Search by word, reading, contributor, filename or batch ID. Expand an import to see individual rows, meanings and examples. Names are self-reported. Older events without a label show Unknown. An export record indicates that the server generated a vocabulary file and gives the word count. It does not confirm a completed download.

Production runs from `main` only. Follow the [Pi update steps](docs/PI_SETUP.md#update-kotoba) to deploy a merged release with `make deploy`. Raw Compose commands bypass the branch check.

### Learning new words

Due reviews come first. By default, study up to five unfamiliar words with
their answers visible, then recall them without hints. Use **Learned it**
to move a word to practice, **Need more time** to revisit it after the other
introductions, or **Already know** to go directly to regular rating.

During practice, reveal the answer and choose **Forgot** to study it again,
**Almost** to retry, or **Remembered** to record a Good review. Only ratings
affect FSRS, review statistics and daily usage. Resume in the same deck or
global session during the same study day. In Settings → Study, adjust batch
size, practice, example visibility, or disable introductions for the original
workflow.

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

### Sample vocabulary

After migration, run `make seed` to populate the local `kotoba_dev` database using `psql`. For a different local development or test database ending in `_dev` or `_test`, use `psql -X -v ON_ERROR_STOP=1 -d my_app_dev -f seed.sql`. The script skips existing spelling and reading pairs and preserves edited seed entries on repeat runs.

An empty database gets 200 words in ten topics, 205 bilingual examples and 600 new cards. The extra **Practice · Word history** deck shares five of those words. Study this deck, reveal an answer and open **History** to preview or revert an example from `additional-meanings.json`. No review events are fabricated. Settings still govern which card types and how many new words appear today.

### Development servers

Development runs at http://127.0.0.1:3039 and uses a proxy to localhost port 8000. Tests create data. The restore flag enables destructive round-trip tests only for disposable databases. Production uses Caddy for same-origin routing. See [API](docs/API.md), [architecture](docs/ARCHITECTURE.md), [schema](docs/DATABASE.md), [scheduling](docs/SRS.md) and [checklist](TASKS.md).

## Code quality

Run `make install` once, then use `make format` to rewrite Python, SQL and frontend files. Use `make lint` for Ruff, inline SQL checks and Biome, `make format-check` to verify formatting, or `make check` to include both checks plus mypy and TypeScript.

Keep SQL inline in the relevant Python module. The backend formatter reads SQL literals from Python syntax trees and uses the PostgreSQL dialect of sql-formatter installed by pnpm. Use uppercase keywords and functions, four-space indentation and named SQLAlchemy parameters. Check dynamic queries against PostgreSQL after edits.

## Deck images

Open Decks and select the gear next to a deck or create a new one. Upload a JPEG, PNG or WebP up to 5 MB and 20 megapixels. Save the deck to apply the image. Choose **Use crane logo** to remove the reference. Kotoba converts covers to WebP at up to 768 pixels and strips metadata. Local PostgreSQL includes the image data in backups. Version 4 JSON snapshots include image bytes and word history and support moving between installations.

## Contributing

Branch from the latest `develop` and open feature pull requests against `develop`. Run `make check` before submitting. Production release pull requests go from `develop` to `main` and use a merge commit, which keeps the release history connected to `develop`. Only a hotfix pull request from another branch into `main` triggers the automatic sync back to `develop`. If that sync conflicts, resolve it in a pull request to `develop` before the next production release. Use synthetic examples in bug reports and omit credentials, personal vocabulary, backups and deployment addresses.

## License

Kotoba is available under the [MIT License](LICENSE).
