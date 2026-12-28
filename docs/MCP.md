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

## Scope and privacy

- The tools are `list_decks`, `search_vocabulary`, `create_deck` and `add_vocabulary`. There are no delete, SQL, shell or review tools. Writes take effect immediately. Keep client approval prompts enabled for writes.
- Use exact deck names. Duplicate spelling and reading pairs are rejected. Search before retrying a timed-out write.
- SSH connects directly to the private origin. Only register this server with trusted clients. Tool results enter the agent context and may be sent to its model provider. Review code changes in the registered checkout before running them.
- Remove the integration with `codex mcp remove kotoba-pi`. Run tests with `cd agent && uv run --frozen python -m unittest`.
