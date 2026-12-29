# Use Kotoba from an MCP client

The optional Python server runs on the computer hosting the agent. It speaks MCP over standard input and output. Each Pi tool call opens a temporary SSH forward to Kotoba on the Pi’s port 8080 (loopback by default). The server closes the connection after the call. No change to Docker, DNS, Cloudflare Access or PostgreSQL is required.

## Connect Codex to the Pi

Install uv and OpenSSH. From the repository root on macOS or Linux, replace `pi` with your SSH alias. Verify the host key and configure key-based login first. The alias must permit forwarding to 127.0.0.1:8080. Prefer a dedicated restricted SSH key.

```sh
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes pi 'curl -fsS http://127.0.0.1:8080/api/v1/health'
codex mcp add kotoba-pi --env KOTOBA_SSH=pi -- "$(command -v uv)" --directory "$PWD/agent" run --frozen python server.py
codex mcp get kotoba-pi
```

Replace the placeholders, including angle brackets, with your own values. For a nonstandard SSH port, add `--env KOTOBA_SSH_PORT=<port>` before the standalone `--`. If Docker publishes port 8080 on a specific LAN address, also set `--env KOTOBA_ORIGIN_IP=<lan-ip>` using the actual Pi address. Use that same address in the health check. The SSH alias and these options stay in your local Codex configuration.

Expect a healthy response before using the live library. A timeout usually means your SSH destination is unreachable. Check the address and network or VPN. A running public website does not establish SSH connectivity. The server never falls back to another database.

Start a new Codex session. Try these prompts in order.

1. “Use kotoba-pi to list my decks and search for 余裕.”
2. “Create a deck called Everyday Japanese if it doesn’t exist.”
3. “Add 余裕, reading よゆう, meaning ‘time to spare’ to Everyday Japanese. Include the example 時間に余裕がある。”

## Local development

For a separate library running on this computer, register a distinct server.

```sh
codex mcp add kotoba-local --env KOTOBA_LOCAL=1 -- "$(command -v uv)" --directory "$PWD/agent" run --frozen python server.py
```

## Available tools

| Tool | Behavior |
| --- | --- |
| `list_decks` | List names, IDs and counts. |
| `search_vocabulary` | Search spelling, reading or meaning, optionally by deck ID. |
| `get_vocabulary` | Fetch a full entry by word ID, including examples, notes, sources and cards. |
| `create_deck` | Create a named deck with an optional description. |
| `add_vocabulary` | Add one entry to an existing deck by name. |
| `bulk_add_vocabulary` | Add 1–100 entries to one existing deck. Each needs word, reading and meanings. Uses the same duplicate handling as single additions. |
| `update_vocabulary` | Pass a word ID and a changes object. Supplied lists replace existing values. Omitted and null fields stay unchanged. Pass an empty list to clear examples or tags, or an empty string to clear notes. Decks, sources and card schedules are retained. |
| `get_statistics` | Review metrics for 1–366 days (default 30), activity and a seven-day forecast. |
| `get_weak_words` | Up to 12 studied cards ranked by lifetime lapses then difficulty. Multiple card types may represent one word. |
| `get_due_cards` | Queue totals and up to 30 eligible cards in review order (default 10). No session is created. |

The last three tools accept an optional deck ID. Use the word ID from a search or queue result for edits, not the card ID. Read an entry before replacing its lists.

Submit additions directly without a vocabulary search. Both add tools make one request to the existing deck by exact name. The backend compares normalized spelling and reading, including earlier rows from the same batch. A different reading creates a separate entry. A unique match gains new meanings, examples, tags and deck memberships. Existing notes, JLPT level and part of speech take precedence. Review schedules stay intact. An ambiguous match stays unchanged.

Both tools return import counts instead of a word record. Use `batch_id` to identify the import in word history. Check `updated`, `inserted`, `linked_to_deck`, `skipped` and `failed`. Resolve any one-based `ambiguous_rows` manually. A malformed batch or unknown deck rejects the request before writing.

Deploy the matching API before using additions, edits and queue previews. Restart the MCP server and reconnect the client to discover all ten tools. No database migration is needed for these changes.

Set the optional `KOTOBA_ACTOR` environment variable on the MCP server to label future contributions in Lineage. The default is `Agent`. This label is supplied by the client and does not verify identity.

## Scope and privacy

- There are no delete, SQL, shell or review grading tools. Writes take effect immediately. Keep client approval prompts enabled for writes.
- Repeating an addition records the new source without duplicating values. Check for saved changes before retrying edits after a timeout.
- SSH connects directly to the private origin. Only register this server with trusted clients. Tool results enter the agent context and may be sent to its model provider. Review code changes in the registered checkout before running them.
- Remove the integration with `codex mcp remove kotoba-pi`. Run tests with `cd agent && uv run --frozen python -m unittest`.

## Words discovered during review

Reveal an answer and choose **Flag word** beside an example. Select Japanese
text before opening the dialog, tap the first and last characters, or type the
exact phrase. Choose **Save flag**. Reopen the dialog to remove a pending flag.
Flagging leaves the current review and its schedule alone.

After deploying migration 008 and the updated application, restart the MCP
client to load the new tools. Ask the agent:

> Process my flagged words. Use the sentence to find the dictionary form and
> the right English meaning. Add a kana reading and a Japanese example with
> its reading and English translation. Use each suggested deck and ask me
> about any unclear cases.

The agent reads selections with `list_flagged_words` and calls
`resolve_flagged_word` for each clear match. A deck session supplies its deck.
Global review suggests a deck only if the source word belongs to exactly one.
The agent can use a different existing deck on request. Failed or ambiguous
imports stay pending. Processing runs when requested.
