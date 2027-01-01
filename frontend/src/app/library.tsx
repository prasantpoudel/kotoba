import { VideoSources } from "./video-sources";
import { ExportWords } from "./export-words";
import { Pencil, Settings } from "lucide-react";
import { useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import {
  type Stats,
  type Word,
  type Deck,
  chapterName,
  useData,
  useSave,
  states,
  split,
  kinds,
} from "./api";
type Props = { decks: Deck[]; edit: (w: Word | null) => void };
export function Editor({
  word: w,
  close,
  decks,
}: {
  word: Word | null;
  close: () => void;
  decks: Deck[];
}) {
  const {
    register,
    handleSubmit,
    formState: { isSubmitting },
  } = useForm<Record<string, string>>();
  const save = useSave(),
    [error, msg] = useState("");
  const [types, set] = useState(w?.cards.map((c) => c.kind) || []);
  const submit = handleSubmit(async (data) => {
    const payload = {
      ...data,
      meanings: split(data.meanings),
      decks: split(data.decks),
      tags: split(data.tags),
      sources: split(data.sources),
      types: types.length ? types : null,
      examples: data.examples
        .split("\n")
        .filter(Boolean)
        .map((line) => {
          const [japanese, english = "", reading = ""] = line.split("|");
          return { japanese, english, reading };
        }),
    };
    if (
      !z
        .object({
          word: z.string().trim().min(1),
          reading: z.string().trim().min(1),
          meanings: z.array(z.string()).min(1),
        })
        .safeParse(payload).success
    )
      return msg("Enter a word, reading and meaning.");
    try {
      await save(
        w
          ? "vocabulary/" + w.id
          : "vocabulary" +
              (error.includes("Same spelling") ? "?separate=true" : ""),
        payload,
        w ? "PUT" : "POST",
      );
      close();
    } catch (e) {
      msg(String(e));
    }
  });
  function field(key: string, label: string, value = "", required = false) {
    return (
      <label>
        {label}
        <input
          {...register(key)}
          required={required}
          defaultValue={value}
          list={key === "decks" ? "names" : undefined}
        />
      </label>
    );
  }
  return (
    <div className="veil">
      <form className="sheet" onSubmit={submit}>
        <header>
          <h2>{w ? "Edit word" : "Add vocabulary"}</h2>
          <button type="button" onClick={close}>
            Close
          </button>
        </header>
        {field("word", "Japanese word", w?.word, true)}
        {field("reading", "Reading", w?.reading, true)}
        {field(
          "meanings",
          "English meanings · separate with |",
          w?.meanings.join("|"),
          true,
        )}
        {field("decks", "Decks · separate with |", w?.decks.join("|"))}
        <datalist id="names">
          {decks.map((d) => (
            <option key={d.id}>{d.name}</option>
          ))}
        </datalist>
        <details open={!!w}>
          <summary>Details and card types</summary>
          {field("part_of_speech", "Part of speech", w?.part_of_speech)}
          {field("jlpt_level", "JLPT level", w?.jlpt_level)}
          {field("tags", "Tags · separate with |", w?.tags.join("|"))}
          {field("sources", "Sources · separate with |", w?.sources.join("|"))}
          <label>
            Examples · Japanese | English | Reading, one per line
            <textarea
              {...register("examples")}
              defaultValue={w?.examples
                .map((x) => [x.japanese, x.english, x.reading].join("|"))
                .join("\n")}
            />
          </label>
          <label>
            Notes
            <textarea {...register("notes")} defaultValue={w?.notes} />
          </label>
          <p>
            Generate cards · blank uses Settings. Enable types there to study
            them.
          </p>
          {kinds.map((k) => (
            <label key={k}>
              <input
                type="checkbox"
                disabled={w?.cards.some((c) => c.kind === k)}
                checked={types.includes(k)}
                onChange={(e) =>
                  set(
                    e.target.checked
                      ? [...types, k]
                      : types.filter((t) => t !== k),
                  )
                }
              />
              {k}
            </label>
          ))}
          {w?.cards.map((c) => (
            <p key={c.id}>
              {c.kind} · {states[c.state]} · {new Date(c.due).toLocaleString()}{" "}
              <button
                type="button"
                onClick={async () => {
                  await save(
                    "cards/" +
                      c.id +
                      "/" +
                      (c.suspended ? "resume" : "suspend"),
                  );
                  close();
                }}
              >
                {c.suspended ? "Resume" : "Suspend"}
              </button>
            </p>
          ))}
          {w && (
            <button
              type="button"
              onClick={async () => {
                if (confirm("Archive this word and its cards?")) {
                  await save("vocabulary/" + w.id, undefined, "DELETE");
                  close();
                }
              }}
            >
              Archive word
            </button>
          )}
        </details>
        <p role="alert">{error}</p>
        <button type="submit" className="primary wide" disabled={isSubmitting}>
          {error.includes("Same spelling")
            ? "Create separate entry"
            : "Save word"}
        </button>
      </form>
    </div>
  );
}
export function Library({
  decks,
  edit,
  query,
  deck,
}: Props & { query: string; deck: string }) {
  const save = useSave(),
    [page, go] = useState(0),
    [filters, set] = useState<Record<string, string>>({
      ...(query ? { q: query } : {}),
      ...(deck ? { deck } : {}),
    }),
    [ids, pick] = useState<string[]>([]);
  const counts = useData<Stats>(
    "statistics?days=1" + (filters.deck ? "&deck=" + filters.deck : ""),
  );
  const words = useData<Word[]>(
    "vocabulary?" + new URLSearchParams({ ...filters, page: String(page) }),
  );
  function change(key: string, v: string) {
    const f = { ...filters, [key]: v };
    if (!v) delete f[key];
    set(f);
    go(0);
    pick([]);
  }
  return (
    <>
      <header>
        <div>
          <h1>Vocabulary</h1>
          <p>Browse and manage Japanese words across all decks</p>
        </div>
        <div className="row">
          <ExportWords label="Export JSON" />
          <button type="button" className="primary" onClick={() => edit(null)}>
            + Add word
          </button>
        </div>
      </header>
      {counts && (
        <section className="panel summary">
          {["Active cards", ...states].map((label, i) => (
            <div key={label}>
              <small>{label}</small>
              <h3>
                {i
                  ? counts.states[i - 1]
                  : counts.states.reduce((a, b) => a + b, 0)}
              </h3>
            </div>
          ))}
        </section>
      )}
      <div className="row filters">
        <input
          defaultValue={query}
          placeholder="Search word, reading or meaning"
          onChange={(e) => change("q", e.target.value)}
        />
        <select
          defaultValue={deck}
          onChange={(e) => change("deck", e.target.value)}
        >
          <option value="">All decks</option>
          {decks.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </select>
        <select onChange={(e) => change("state", e.target.value)}>
          <option value="">All states</option>
          {states.map((s, i) => (
            <option key={s} value={i}>
              {s}
            </option>
          ))}
        </select>
        {["tag", "level"].map((k) => (
          <input
            key={k}
            placeholder={k === "tag" ? "Tag" : "JLPT level"}
            onChange={(e) => change(k, e.target.value)}
          />
        ))}
      </div>
      {ids.length > 0 &&
        ["decks", "tags"].map((k) => (
          <button
            type="button"
            key={k}
            onClick={async () => {
              const v = prompt("Assign " + k + " separated by |");
              if (v) {
                await save("bulk", { ids, [k]: split(v) });
                pick([]);
              }
            }}
          >
            Assign {k} ({ids.length})
          </button>
        ))}
      <div className="tablebox">
        <table>
          <thead>
            <tr>
              {[
                "Select",
                "Word",
                "Reading",
                "Meaning",
                "Deck",
                "Part of speech",
                "Next review",
                "State",
                "Edit",
              ].map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {words?.map((w) => {
              const c = w.cards
                .filter((x) => !x.suspended)
                .sort((a, b) => a.due.localeCompare(b.due))[0];
              return (
                <tr key={w.id} className={ids.includes(w.id) ? "selected" : ""}>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={"Select " + w.word}
                      checked={ids.includes(w.id)}
                      onChange={(e) =>
                        pick(
                          e.target.checked
                            ? [...ids, w.id]
                            : ids.filter((id) => id !== w.id),
                        )
                      }
                    />
                  </td>
                  <td>
                    <button
                      className="plain"
                      type="button"
                      onClick={() => edit(w)}
                    >
                      {w.word}
                    </button>
                  </td>
                  <td>{w.reading}</td>
                  <td>
                    {w.meanings.join(", ")}
                    <VideoSources sources={w.sources} />
                  </td>
                  <td>{w.decks.join(", ") || "—"}</td>
                  <td>{w.part_of_speech || "—"}</td>
                  <td>
                    {!c
                      ? "—"
                      : new Date(c.due) <= new Date()
                        ? "Due now"
                        : new Date(c.due).toLocaleDateString()}
                  </td>
                  <td>
                    <span className={"pill state" + c?.state}>
                      {c ? states[c.state] : "Suspended"}
                    </span>
                  </td>
                  <td>
                    <button
                      className="plain"
                      type="button"
                      aria-label={"Edit " + w.word}
                      onClick={() => edit(w)}
                    >
                      <Pencil />
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {!words?.length && (
          <p className="empty">
            {!words
              ? "Loading…"
              : "No matching words. Add a word or import a file below."}
          </p>
        )}
      </div>
      <header>
        <button type="button" disabled={!page} onClick={() => go(page - 1)}>
          Previous
        </button>
        {page + 1}
        <button
          type="button"
          disabled={words?.length !== 30}
          onClick={() => go(page + 1)}
        >
          Next
        </button>
      </header>
    </>
  );
}
function Cover({ src }: { src?: string | null }) {
  return (
    <div
      className="cover"
      style={
        src
          ? { backgroundImage: 'url("' + src + '"),url(/crane.svg)' }
          : undefined
      }
    />
  );
}
function imageUrl(deck?: Deck | null) {
  return deck?.image_key ? "/api/v1/deck-images/" + deck.image_key : null;
}
function StudyButton({
  deck: d,
  compact,
  start,
}: {
  deck: Deck;
  compact: boolean;
  start: (id: string, scope?: string) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [chosen, choose] = useState<string>();
  const paused = d.srs_enabled === false;
  const current = d.chapters?.find((c) => !c.locked && c.remaining > 0);
  const next = d.chapters?.find((c) => c.locked);

  const scope =
    chosen === "study" ||
    d.chapters?.some(
      ({ part, unit, locked }) =>
        !locked && chosen?.endsWith(":" + part + ":" + unit),
    )
      ? chosen
      : current
        ? "through:" + current.part + ":" + current.unit
        : "study";
  return (
    <>
      <button
        type="button"
        className={compact ? "plain" : "primary"}
        disabled={paused}
        onClick={() =>
          d.chapters?.length ? dialog.current?.showModal() : start(d.id)
        }
      >
        {paused ? "Paused" : "Study →"}
      </button>

      {!!d.chapters?.length && (
        <dialog
          ref={dialog}
          className="chapter-dialog"
          aria-label={"Study " + d.name}
        >
          <h2>{d.name}</h2>
          <label className="chapter-select">
            Study range
            <select
              aria-label={"Study range for " + d.name}
              value={scope}
              disabled={paused}
              onChange={(e) => choose(e.target.value)}
            >
              <option value="study">
                {d.locked_words ? "All unlocked" : "Whole deck"} ·{" "}
                {d.total - (d.locked_words ?? 0)} words
              </option>
              {(["chapter", "through"] as const).map((mode) => (
                <optgroup
                  key={mode}
                  label={
                    mode === "chapter" ? "One chapter" : "From the beginning"
                  }
                >
                  {d.chapters?.map(
                    ({ part, unit, count, through, locked, remaining }) => (
                      <option
                        disabled={locked}
                        key={part + ":" + unit}
                        value={mode + ":" + part + ":" + unit}
                      >
                        {mode === "chapter" ? "Only " : "Through "}
                        {chapterName(part, unit)} (
                        {mode === "chapter" ? count : through})
                        {locked ? " · Locked" : !remaining ? " · Complete" : ""}
                      </option>
                    ),
                  )}
                </optgroup>
              ))}
            </select>
          </label>
          {current && (
            <progress
              aria-label="Chapter progress"
              value={current.count - current.remaining}
              max={current.count}
            />
          )}
          <small>
            {current ? (
              <>
                {chapterName(current.part, current.unit)} · Rate{" "}
                {current.remaining} more{" "}
                {current.remaining === 1 ? "word" : "words"}
                {next
                  ? " to unlock " + chapterName(next.part, next.unit)
                  : " to finish"}
              </>
            ) : (
              "All chapters complete"
            )}
          </small>
          <div className="chapter-actions">
            <button type="button" onClick={() => dialog.current?.close()}>
              Cancel
            </button>
            <button
              type="button"
              disabled={paused}
              className="primary"
              onClick={() => {
                dialog.current?.close();
                start(d.id, scope);
              }}
            >
              Start study →
            </button>
          </div>
        </dialog>
      )}
    </>
  );
}

export function Decks({
  decks,
  start,
  browse,
  read,
  compact = false,
}: {
  decks: Deck[];
  start: (id: string, scope?: string) => void;
  browse: (id: string) => void;
  read: (deck: Deck) => void;
  compact?: boolean;
}) {
  const [image, preview] = useState<string | null | undefined>();
  const [saving, busy] = useState(false);
  const [issue, warn] = useState("");
  function changeDeck(next: Deck | null | undefined) {
    preview(undefined);
    warn("");
    set(next);
  }
  const [editing, set] = useState<Deck | null | undefined>(),
    save = useSave(),
    [list, view] = useState(false),
    [query, search] = useState("");
  return (
    <>
      <header>
        <div>
          {compact ? (
            <h2>Decks ({decks.length})</h2>
          ) : (
            <>
              <h1>
                Decks <small className="pill">{decks.length}</small>
              </h1>
              <p>Organize your vocabulary and study by deck</p>
            </>
          )}
        </div>
        <div className="row">
          <button type="button" onClick={() => changeDeck(null)}>
            + New deck
          </button>
          {!compact && (
            <button className="primary" type="button" onClick={() => start("")}>
              Study all due
            </button>
          )}
        </div>
      </header>
      {editing !== undefined && (
        <div className="veil">
          <form
            className="sheet"
            onSubmit={async (e) => {
              e.preventDefault();
              const data = Object.fromEntries(new FormData(e.currentTarget));
              busy(true);
              try {
                await save(
                  editing ? "decks/" + editing.id : "decks",
                  {
                    ...data,
                    image:
                      image === undefined
                        ? undefined
                        : image === null
                          ? null
                          : image.split(",")[1],
                    srs_enabled: data.srs_enabled === "on",
                    daily_new_limit: data.daily_new_limit || null,
                    daily_review_limit: data.daily_review_limit || null,
                  },
                  editing ? "PUT" : "POST",
                );
                changeDeck(undefined);
              } catch (error) {
                warn(String(error));
              } finally {
                busy(false);
              }
            }}
          >
            <h2>{editing ? "Edit deck" : "New deck"}</h2>
            <div className="artwork">
              <Cover src={image === undefined ? imageUrl(editing) : image} />
              <div>
                <label>
                  Deck image · JPG, PNG or WebP up to 5 MB
                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    disabled={saving}
                    onChange={(e) => {
                      const file = e.target.files?.[0];
                      e.target.value = "";
                      if (!file) return;
                      if (file.size > 5 * 1024 * 1024)
                        return warn("Choose an image up to 5 MB.");
                      warn("");
                      busy(true);
                      const reader = new FileReader();
                      reader.onload = () => preview(String(reader.result));
                      reader.onerror = () => warn("Unable to read image");
                      reader.onloadend = () => busy(false);
                      reader.readAsDataURL(file);
                    }}
                  />
                </label>
                {(image === undefined ? editing?.image_key : image) && (
                  <button
                    type="button"
                    disabled={saving}
                    onClick={() => {
                      preview(null);
                      warn("");
                    }}
                  >
                    Use crane logo
                  </button>
                )}
              </div>
            </div>
            {issue && <p role="alert">{issue}</p>}
            <input
              required
              name="name"
              placeholder="Deck name"
              defaultValue={editing?.name}
            />
            <input
              name="description"
              placeholder="Description"
              defaultValue={editing?.description}
            />
            <input
              type="color"
              name="color"
              defaultValue={editing?.color || "#356553"}
            />
            <label className="deck-srs-setting">
              <input
                type="checkbox"
                name="srs_enabled"
                defaultChecked={editing?.srs_enabled ?? true}
              />
              <span>
                Include in daily SRS
                <small>
                  Pausing keeps the cards and their review progress in this
                  deck.
                </small>
              </span>
            </label>
            <input
              type="number"
              min="0"
              name="daily_new_limit"
              placeholder="New word limit"
              defaultValue={editing?.daily_new_limit ?? ""}
            />
            <input
              type="number"
              min="0"
              name="daily_review_limit"
              placeholder="Review limit"
              defaultValue={editing?.daily_review_limit ?? ""}
            />
            <button type="submit" className="primary" disabled={saving}>
              Save deck
            </button>
            <button type="button" onClick={() => changeDeck(undefined)}>
              Cancel
            </button>
            {editing && (
              <button
                type="button"
                onClick={async () => {
                  if (confirm("Remove deck? Words will remain.")) {
                    await save("decks/" + editing.id, undefined, "DELETE");
                    changeDeck(undefined);
                  }
                }}
              >
                Delete
              </button>
            )}
          </form>
        </div>
      )}
      {decks.length > 0 && (
        <div className="row deckfilters">
          {!compact && (
            <input
              placeholder="Filter decks…"
              onChange={(e) => search(e.target.value)}
            />
          )}
          <button
            type="button"
            className={!list ? "active" : ""}
            onClick={() => view(false)}
          >
            Grid
          </button>
          <button
            type="button"
            className={list ? "active" : ""}
            onClick={() => view(true)}
          >
            List
          </button>
        </div>
      )}
      <div className={list ? "stack" : "pair"}>
        {decks
          .filter((d) => d.name.toLowerCase().includes(query.toLowerCase()))
          .map((d) => {
            const paused = d.srs_enabled === false;
            return (
              <section
                key={d.id}
                className={"line panel " + (compact ? "compact" : "")}
              >
                <Cover src={imageUrl(d)} />
                <div className="grow">
                  <h3>
                    <i style={{ background: d.color }} />
                    {d.name}
                    {!!d.chapters?.length && (
                      <span className="pill state2">Chapter study</span>
                    )}
                    {paused && <span className="pill">Paused</span>}
                  </h3>
                  {d.description && <p>{d.description}</p>}
                  <small>
                    {d.total} words · {d.learned} in review{" "}
                    {compact && " · " + d.due + " due · " + d.fresh + " new"}
                  </small>
                  <progress value={d.learned} max={d.total || 1} />
                  {!compact && (
                    <div className="row badges">
                      <span className="pill late">{d.due} due</span>
                      <span className="pill state2">{d.fresh} new</span>
                      <span className="pill state1">{d.learning} learning</span>
                    </div>
                  )}
                  {!compact && (
                    <p>
                      Daily limits · {d.daily_new_limit ?? "Default"} new ·{" "}
                      {d.daily_review_limit ?? "Default"} reviews
                    </p>
                  )}
                  <div className="row">
                    <StudyButton deck={d} compact={compact} start={start} />
                    {!compact && (
                      <>
                        <button
                          type="button"
                          disabled={!d.total}
                          onClick={() => read(d)}
                        >
                          Read
                        </button>
                        <button type="button" onClick={() => browse(d.id)}>
                          Browse cards
                        </button>
                        <button
                          type="button"
                          aria-label={"Edit " + d.name}
                          onClick={() => changeDeck(d)}
                        >
                          <Settings />
                        </button>
                      </>
                    )}
                  </div>
                </div>
              </section>
            );
          })}
      </div>
      {!decks.length && (
        <section className="panel empty">
          <Cover />
          <h3>Create your first deck</h3>
          <p>Group words by exam or topic, then start a review.</p>
          <button
            className="primary"
            type="button"
            onClick={() => changeDeck(null)}
          >
            Create deck
          </button>
        </section>
      )}
    </>
  );
}
