import { useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { History } from "lucide-react";
import { request, useSave, type Word } from "./api";

type Value =
  string | { japanese: string; english: string; reading: string } | null;
export type Change = {
  action: "add" | "remove" | "set" | "shared" | "undo";
  field?: string;
  value?: Value;
  previous?: Value;
};
type Revision = {
  id: string;
  created_at: string;
  origin: string;
  actor: string | null;
  batch_id: string | null;
  filename: string | null;
  row_number: number | null;
  prior: Partial<Word>;
  changes: (Change & { id: string; active: boolean })[];
};
type Timeline = { baseline: Partial<Word>; revisions: Revision[] };
type Selection = { revision: string; contribution?: string; latest: string };
function display(value?: Value) {
  if (!value) return "Empty";
  return typeof value === "string"
    ? value
    : [value.japanese, value.reading, value.english]
        .filter(Boolean)
        .join(" · ");
}
export function describeChange(change: Change) {
  if (change.action === "undo") return "Reverted earlier contributions";
  const field = change.field?.replaceAll("_", " ");
  const verb = {
    add: "Added",
    remove: "Removed",
    shared: "Also supplied",
    set: "Changed",
  }[change.action];
  const from =
    change.action === "set" && change.previous
      ? display(change.previous) + " → "
      : "";
  return verb + " · " + field + " · " + from + display(change.value);
}

export function WordHistory({
  word,
  edit,
}: {
  word: Word;
  edit: (word: Word) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  const [preview, setPreview] = useState<{
    selection: Selection;
    changes: Change[];
  } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const save = useSave();
  const path = "vocabulary/" + word.id;
  const history = useQuery<Timeline>({
    queryKey: [path + "/history"],
    queryFn: () => request<Timeline>(path + "/history"),
    enabled: open,
  });
  async function revert(selection: Selection, confirm = false) {
    setBusy(true);
    setError("");
    try {
      if (confirm) {
        await save(path + "/revert", { ...selection, confirm: true });
        dialog.current?.close();
      } else {
        const result = await request<{ changes: Change[] }>(
          path + "/revert",
          "POST",
          selection,
        );
        setPreview({ selection, changes: result.changes });
        dialog.current?.scrollTo(0, 0);
      }
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  const data = history.data;
  return (
    <>
      <button
        type="button"
        className="history-trigger"
        onClick={() => {
          setOpen(true);
          dialog.current?.showModal();
        }}
      >
        <History size={16} />
        History
      </button>
      <dialog
        ref={dialog}
        aria-label="Word history"
        className="word-history"
        onCancel={(e) => {
          if (busy) e.preventDefault();
        }}
        onClose={() => {
          setOpen(false);
          setPreview(null);
          setError("");
        }}
      >
        <div className="row">
          <strong>
            {preview ? "Preview revert" : "Word history"} · {word.word}
          </strong>
          <button
            type="button"
            disabled={busy}
            onClick={() => dialog.current?.close()}
          >
            Close
          </button>
        </div>
        {error && <p role="alert">{error}</p>}
        {preview ? (
          <>
            <p>Only this word will change. Review progress stays intact.</p>
            {preview.changes.length ? (
              preview.changes.map((c) => (
                <p key={JSON.stringify(c)}>{describeChange(c)}</p>
              ))
            ) : (
              <p>
                Only the source record changes. Other contributions or later
                edits keep the current values.
              </p>
            )}
            <div className="row">
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setPreview(null);
                  setError("");
                }}
              >
                Cancel
              </button>
              <button
                type="button"
                className="primary"
                disabled={busy}
                onClick={() => revert(preview.selection, true)}
              >
                Confirm revert
              </button>
            </div>
          </>
        ) : (
          <>
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                dialog.current?.close();
                edit(word);
              }}
            >
              Edit word
            </button>
            {history.isError ? (
              <p role="alert">Could not load history. Reopen to retry.</p>
            ) : !data ? (
              <p>Loading history…</p>
            ) : (
              <>
                {data.revisions.map((r) => {
                  const select = (contribution?: string) =>
                    revert({
                      latest: data.revisions[0].id,
                      revision: r.id,
                      contribution,
                    });
                  const eligible = (c: Revision["changes"][number]) =>
                    c.active &&
                    (r.prior.word ||
                      !["word", "reading"].includes(c.field || ""));
                  return (
                    <div className="revision" key={r.id}>
                      <b>{r.filename || r.origin}</b>
                      <small>
                        {new Date(r.created_at).toLocaleString()} ·{" "}
                        {r.actor || "Unknown"}
                        {r.batch_id &&
                          " · " +
                            r.origin +
                            " · Batch " +
                            r.batch_id.slice(0, 8) +
                            " · Row " +
                            r.row_number}
                      </small>
                      {r.changes.map((c) => (
                        <div className="row" key={c.id}>
                          <span>
                            {describeChange(c)}
                            {!c.active && " (reverted)"}
                          </span>
                          {eligible(c) &&
                            ["meanings", "examples"].includes(
                              c.field || "",
                            ) && (
                              <button
                                type="button"
                                disabled={busy}
                                onClick={() => select(c.id)}
                              >
                                Revert item
                              </button>
                            )}
                        </div>
                      ))}
                      {r.changes.some(eligible) && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => select()}
                        >
                          {r.batch_id
                            ? "Revert import for this word"
                            : r.origin === "Revert"
                              ? "Undo revert"
                              : "Revert edit"}
                        </button>
                      )}
                    </div>
                  );
                })}
                {data.baseline.word && (
                  <div className="revision">
                    <b>Before tracking began</b>
                    <p>
                      {data.baseline.word} · {data.baseline.reading} ·{" "}
                      {data.baseline.meanings?.join(", ")}
                    </p>
                    {data.baseline.examples?.map((e) => (
                      <p key={JSON.stringify(e)}>
                        {e.japanese} {e.english}
                      </p>
                    ))}
                  </div>
                )}
              </>
            )}
          </>
        )}
      </dialog>
    </>
  );
}
