import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, Search } from "lucide-react";
import { request } from "./api";
import { describeChange, type Change } from "./word-history";

type Event = {
  id: string;
  kind: string;
  actor: string | null;
  source: string;
  created_at: string;
  filename: string | null;
  mode: string | null;
  word: string | null;
  reading: string | null;
  summary: {
    received: number;
    inserted: number;
    updated: number;
    skipped: number;
    linked_to_deck: number;
    failed: number;
    ambiguous_rows: number[];
    exported: number;
  } | null;
};
type Page<T> = { items: T[]; more: boolean };
type Entry = {
  row: number | null;
  word: string;
  reading: string;
  changes: Change[];
};

function Pages({
  page,
  more,
  go,
}: {
  page: number;
  more: boolean;
  go: (n: number) => void;
}) {
  if (!page && !more) return null;
  return (
    <div className="row lineage-pages">
      <button type="button" disabled={!page} onClick={() => go(page - 1)}>
        Previous
      </button>
      Page {page + 1}
      <button type="button" disabled={!more} onClick={() => go(page + 1)}>
        Next
      </button>
    </div>
  );
}

function Entries({ event, query }: { event: Event; query: string }) {
  const [page, go] = useState(0);
  const [term, setTerm] = useState(query);
  const base = event.kind === "Baseline";
  const url =
    "lineage/" +
    event.id +
    (base ? "/baseline" : "?page=" + page + "&q=" + encodeURIComponent(term));
  const { data, isError } = useQuery({
    queryKey: [url],
    queryFn: () => request<Page<Entry>>(url),
  });
  if (isError) return <p role="alert">Unable to load changes.</p>;
  if (!data) return <p>Loading changes…</p>;
  return (
    <>
      {base && (
        <p>
          Earliest available vocabulary. The original contributor and source
          were not recorded.
        </p>
      )}
      {term && (
        <button
          type="button"
          onClick={() => {
            setTerm("");
            go(0);
          }}
        >
          Show all rows
        </button>
      )}
      {data.items.map((entry) => (
        <div key={entry.row || event.id} className="lineage-entry">
          <b lang="ja">
            {entry.word} · {entry.reading}
          </b>
          {entry.row && <small> Row {entry.row}</small>}
          {entry.changes.map((c) => (
            <p key={JSON.stringify(c)}>{describeChange(c)}</p>
          ))}
          {!entry.changes.length && (
            <p>
              {event.kind === "Archive"
                ? "Word archived"
                : "No vocabulary values changed"}
            </p>
          )}
        </div>
      ))}
      <Pages page={page} more={data.more} go={go} />
    </>
  );
}

function Activity({ event: e, query }: { event: Event; query: string }) {
  const [open, toggle] = useState(false);
  const s = e.summary;
  const imported = e.kind === "Import";
  const matched = [e.filename, e.actor, e.id, e.source].some((v) =>
    v?.toLowerCase().includes(query.toLowerCase()),
  );
  return (
    <div className="lineage-event">
      <button
        type="button"
        className="lineage-summary"
        aria-expanded={open}
        onClick={() => toggle(!open)}
      >
        <span className="lineage-label">{e.kind}</span>
        <span>
          <b>{e.word ? e.word + " · " + e.reading : e.filename || e.source}</b>
          <small>
            {imported && e.word
              ? e.source === "MCP"
                ? "Agent"
                : e.source
              : imported
                ? e.source + " · " + e.mode + " · " + s?.received + " rows"
                : e.kind === "Export"
                  ? s?.exported + " words"
                  : e.source}
          </small>
        </span>
        <span>{e.actor || "Unknown"}</span>
        <time dateTime={e.created_at}>
          {new Date(e.created_at).toLocaleString()}
        </time>
        <ChevronDown size={16} />
      </button>
      {open && (
        <div className="lineage-body">
          {imported && s && (
            <>
              <b>
                {s.inserted} added · {s.updated} updated · {s.linked_to_deck}{" "}
                linked · {s.skipped} skipped · {s.failed} failed
              </b>
              {e.word && (
                <p>
                  {[e.filename, e.source, e.mode].filter(Boolean).join(" · ")}
                </p>
              )}
              <p>Batch {e.id}</p>
              {s.failed > 0 && (
                <p>
                  Ambiguous rows left unchanged · {s.ambiguous_rows.join(", ")}
                </p>
              )}
            </>
          )}
          {e.kind === "Export" ? (
            <p>
              Generated a JSON file with {s?.exported} vocabulary entries. No
              copy of the file was retained.
            </p>
          ) : (
            <Entries event={e} query={imported && !matched ? query : ""} />
          )}
        </div>
      )}
    </div>
  );
}

export function Lineage() {
  const [query, search] = useState("");
  const [draft, setDraft] = useState("");
  const [page, go] = useState(0);
  const [kind, filter] = useState("");
  const [actor, setActor] = useState(
    () => localStorage.getItem("kotobaActor") || "Local learner",
  );
  const [saved, setSaved] = useState(false);
  const params = new URLSearchParams({ page: String(page) });
  if (query) params.set("q", query);
  if (kind) params.set("kind", kind);
  const url = "lineage?" + params;
  const { data, isError, refetch } = useQuery({
    queryKey: [url],
    queryFn: () => request<Page<Event>>(url),
    refetchInterval: 30000,
  });
  return (
    <>
      <header>
        <div>
          <h1>Lineage</h1>
          <p>
            Vocabulary changes, imports and exports · Times shown in your local
            time zone
          </p>
        </div>
        <button type="button" onClick={() => refetch()}>
          Refresh
        </button>
      </header>
      <details className="lineage-actor">
        <summary>Contributor on this browser · {actor}</summary>
        <p>
          This label applies to future changes and downloads. Names are
          self-reported and do not verify identity.
        </p>
        <form
          className="row"
          onSubmit={(e) => {
            e.preventDefault();
            localStorage.setItem("kotobaActor", actor.trim());
            setActor(actor.trim());
            setSaved(true);
          }}
        >
          <input
            aria-label="Contributor name"
            required
            maxLength={80}
            value={actor}
            onChange={(e) => {
              setSaved(false);
              setActor(e.target.value);
            }}
          />
          <button type="submit" disabled={!actor.trim()}>
            Save name
          </button>
          {saved && <span role="status">Saved</span>}
        </form>
      </details>
      <form
        className="row lineage-filters"
        onSubmit={(e) => {
          e.preventDefault();
          go(0);
          search(draft.trim());
        }}
      >
        <input
          type="search"
          aria-label="Search lineage"
          placeholder="Word, reading, filename, name or batch ID"
          maxLength={200}
          value={draft}
          onChange={(e) => {
            setDraft(e.target.value);
            if (!e.target.value) {
              go(0);
              search("");
            }
          }}
        />
        <button type="submit">
          <Search size={15} />
          Search
        </button>
        <select
          aria-label="Activity type"
          value={kind}
          onChange={(e) => {
            go(0);
            filter(e.target.value);
          }}
        >
          <option value="">All activity</option>
          {[
            "Import",
            "Export",
            "Added",
            "Edited",
            "Revert",
            "Archive",
            "Baseline",
          ].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
      </form>
      <section className="panel lineage-list">
        <div className="lineage-summary lineage-heading">
          <span>Activity</span>
          <span>Word or file</span>
          <span>Contributor</span>
          <span>When</span>
        </div>
        {isError ? (
          <p role="alert">Could not load lineage. Try Refresh.</p>
        ) : !data ? (
          <p>Loading activity…</p>
        ) : data.items.length === 0 ? (
          <p>No matching activity.</p>
        ) : (
          data.items.map((event) => (
            <Activity key={url + event.id} event={event} query={query} />
          ))
        )}
      </section>
      <Pages page={page} more={data?.more ?? false} go={go} />
    </>
  );
}
