"""Kotoba stdio MCP adapter. Only the operator chooses the API destination."""

import os
import subprocess
import tempfile
import time
from contextlib import contextmanager
from ipaddress import IPv4Address
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field, StringConstraints

server = FastMCP("Kotoba", log_level="WARNING")
read = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
write = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]
Kind = Literal["Recognition", "Reading", "Production"]


class Example(BaseModel):
    japanese: Name
    english: str = ""
    reading: str = ""


@contextmanager
def transport():
    target = os.environ.get("KOTOBA_SSH")
    if not target:
        if os.environ.get("KOTOBA_LOCAL") != "1":
            raise ValueError("Set KOTOBA_SSH or explicitly select KOTOBA_LOCAL=1.")
        yield httpx.HTTPTransport(trust_env=False)
        return

    port = os.environ.get("KOTOBA_SSH_PORT")
    origin = IPv4Address(os.environ.get("KOTOBA_ORIGIN_IP", "127.0.0.1"))
    # A private Unix socket avoids opening any local TCP listener.
    with tempfile.TemporaryDirectory(dir="/tmp") as directory:
        sock = Path(directory) / "api"
        command = [
            "ssh",
            "-NT",
            *(["-p", port] if port is not None else []),
            "-oBatchMode=yes",
            "-oStrictHostKeyChecking=yes",
            "-oConnectTimeout=6",
            "-oExitOnForwardFailure=yes",
            "-oControlMaster=no",
            "-S",
            "none",
            "-L",
            f"{sock}:{origin}:8080",
            "--",
            target,
        ]
        with subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL
        ) as ssh:
            try:
                deadline = time.monotonic() + 10
                while not sock.exists():
                    if ssh.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError(
                            "SSH unavailable. Check the Pi connection and key."
                        )
                    time.sleep(0.05)
                yield httpx.HTTPTransport(uds=str(sock), trust_env=False)
            finally:
                ssh.terminate()
                try:
                    ssh.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    ssh.kill()


@contextmanager
def api():
    with (
        transport() as connection,
        httpx.Client(
            base_url="http://127.0.0.1:8080/api/v1/",
            transport=connection,
            timeout=15,
            trust_env=False,
            follow_redirects=False,
        ) as client,
    ):
        try:
            yield client
        except httpx.RequestError as exc:
            raise RuntimeError(
                "Kotoba unreachable. Check for saved changes before retrying."
            ) from exc


def result(response: httpx.Response):
    if response.status_code == 409:
        raise ValueError("Duplicate or conflicting record. Search before adding again.")
    if not response.is_success:
        raise ValueError(
            f"Kotoba returned HTTP {response.status_code}. Check input and access."
        )
    return response.json()


def summary(item: dict) -> dict:
    return {
        key: item[key] for key in ("id", "word", "reading", "meanings", "decks", "tags")
    }


@server.tool(annotations=read)
def list_decks() -> list[dict]:
    """List deck IDs, names and vocabulary counts."""
    with api() as client:
        return [
            {k: d[k] for k in ("id", "name", "total")}
            for d in result(client.get("decks"))
        ]


@server.tool(annotations=read)
def search_vocabulary(
    query: str, deck_id: UUID | None = None, page: Annotated[int, Field(ge=0)] = 0
) -> list[dict]:
    """Search by spelling, reading or meaning. Pages start at zero and contain up to 30 words."""
    params = {"q": query, "page": str(page)}
    if deck_id:
        params["deck"] = str(deck_id)
    with api() as client:
        return [summary(w) for w in result(client.get("vocabulary", params=params))]


@server.tool(annotations=write)
def create_deck(name: Name, description: str = "") -> dict:
    """Create a deck when requested. Return its ID and name."""
    with api() as client:
        deck = result(
            client.post("decks", json={"name": name, "description": description})
        )
        return {"id": deck["id"], "name": deck["name"]}


@server.tool(annotations=write)
def add_vocabulary(
    deck: Name,
    word: Name,
    reading: Name,
    meanings: Annotated[list[Name], Field(min_length=1)],
    tags: list[Name] | None = None,
    examples: list[Example] | None = None,
    part_of_speech: str | None = None,
    jlpt_level: str | None = None,
    notes: str | None = None,
    types: Annotated[list[Kind], Field(min_length=1)] | None = None,
) -> dict:
    """Add one word to an existing deck by exact name. Omit types to use Kotoba preferences."""
    with api() as client:
        if not any(d["name"] == deck for d in result(client.get("decks"))):
            raise ValueError("Unknown deck. Use list_decks or create_deck first.")
        payload = {
            "word": word,
            "reading": reading,
            "meanings": meanings,
            "decks": [deck],
            "tags": tags or [],
            "examples": [e.model_dump() for e in examples or []],
            "part_of_speech": part_of_speech,
            "jlpt_level": jlpt_level,
            "notes": notes,
            "types": types,
        }
        return summary(result(client.post("vocabulary", json=payload)))


if __name__ == "__main__":
    server.run(transport="stdio")
