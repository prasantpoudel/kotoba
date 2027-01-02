# Kotoba

Kotoba is a self-hosted Japanese vocabulary trainer for one learner. Build decks, import words, and practice recognition, reading and production with FSRS spaced repetition. PostgreSQL stores your library, deck images and review history.

**Keep your library private.** Kotoba has no built-in login. The default Docker setup listens on localhost. Protect the entire site, including the API, before exposing it to the internet.

[Pi deployment](docs/DEPLOYMENT.md) · [Backups and recovery](docs/BACKUPS.md) · [MCP agent setup](docs/MCP.md) · [Development](docs/DEVELOPMENT.md)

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

Open http://127.0.0.1:8080 on the host. Give the API a few seconds for its first migration. Check `docker compose logs backend proxy` if it is unavailable. The default loopback binding allows an SSH tunnel from a Mac with `ssh -N -L 8080:127.0.0.1:8080 user@pi.local`. See [deployment](docs/DEPLOYMENT.md) for iPhone access. Use `docker compose stop` and `docker compose start` to pause and restart. Keep the data and secret volumes together. Removing volumes deletes your library and saved backup credentials.

## First session

1. Create a deck, then add a word with a reading and an English meaning. Add a JPEG, PNG or WebP deck cover up to 5 MB and 20 megapixels if you like.
2. Choose **Study** on the deck or review all decks together. Pausing a deck preserves progress. Words shared with an active deck remain eligible.
3. Press Space to reveal, 1–4 to rate, E to edit and Z to undo the latest rating. Exit and reopen the same study scope to resume.

On **Decks**, choose **Read** to browse words with readings, meanings and examples, even after reaching your daily limit. New words appear first by default. Read remembers the selected chapter and your last word in each chapter and the whole deck on this browser. Previewing any chapter leaves ratings and chapter locks unchanged.

To set a deck’s order, send `PUT /api/v1/decks/{deck_id}/order` with `{"word_ids":["<word UUID>", "..."]}` in the desired sequence. Each request replaces the order for that deck. Read and new cards in deck study follow the list, with unlisted words last. Scheduled reviews and Study all due keep their usual priorities. Send `{"word_ids":[]}` to clear the order. Duplicate IDs or words outside the deck leave the previous order intact.

In an active deck, **Add to SRS** (or **Review now** for a previously rated word) queues one word in **Study all due** even after today’s limit or from a locked chapter. **I know this** skips the word for chapter progress and schedules a review in 7, 30 or 90 days. These choices apply across decks sharing the word. **Undo schedule** restores its normal schedule before the next rating. Only a rating changes the SRS history.

### Study by chapter

On Today or Decks, click **Study** on a deck marked **Chapter study** to choose a range. Rate each playable word once or mark it known to unlock the next chapter. Learning a word without a rating does not count. **Study range** defaults to all chapters through the current one. You can also choose a single unlocked chapter or all unlocked words. Locked new words stay out of daily study too. Each range resumes separately. Ratings and daily limits are shared. Counts show vocabulary in the range, including words that are not due yet.

Speed Master imports already use tags such as `part-01` and `unit-02`. Other decks can use `chapter-01`, `chapter-02`, and so on. Add a part tag when chapter numbering restarts. Words without a chapter, or with multiple parts and multiple chapters that cannot be paired, remain available in the whole deck.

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

## Import and history

In **Vocabulary → Import and export**, preview a UTF-8 CSV or JSON array of up to 5,000 rows and 4 MB. Merge adds distinct values, Skip links matching words to missing decks, and Update replaces fields including omitted optional values. All preserve schedules. Review ambiguous matches manually.

Open **History** after revealing an answer to inspect or revert individual changes. Enable **Developer mode** in Settings to see Lineage in this browser.

## Contributing

Branch from the latest `develop` and open feature pull requests against `develop`. Run `make check` before submitting. Deploy from a clean, up-to-date `develop` checkout after merging. See [Pi deployment](docs/DEPLOYMENT.md#update-kotoba). You can still promote a release to `main` with a merge commit. Only a hotfix pull request from another branch into `main` triggers the automatic sync back to `develop`. If that sync conflicts, resolve it in a pull request to `develop` before the next production release. Use synthetic examples in bug reports and omit credentials, personal vocabulary, backups and deployment addresses.

## License

Kotoba is available under the [MIT License](LICENSE).
