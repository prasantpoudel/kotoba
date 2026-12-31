import { Flag, X } from "lucide-react";
import { Fragment, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { request, type Word } from "./api";

type Pending = { id: string; selection: string; deck: string | null };

export function StudyExample({
  example,
  session,
  kanji,
}: {
  example: Word["examples"][number];
  session?: string;
  kanji?: string;
}) {
  const sentence = useRef<HTMLSpanElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  const [start, setStart] = useState<number | null>(null);
  const [text, setText] = useState("");
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const cache = useQueryClient();
  const path = "flags?example_id=" + example.id;
  const pending = useQuery({
    queryKey: [path],
    queryFn: () => request<Pending[]>(path),
    enabled: open,
  });
  const chars = Array.from(example.japanese);
  function show() {
    const selection = window.getSelection();
    const inside =
      selection &&
      sentence.current?.contains(selection.anchorNode) &&
      sentence.current?.contains(selection.focusNode);
    setText(
      inside && !selection.isCollapsed
        ? selection.toString().trim()
        : kanji
          ? example.japanese
          : "",
    );
    setStart(null);
    setError("");
    setStatus("");
    setOpen(true);
    dialog.current?.showModal();
  }
  function pick(index: number) {
    const first = start ?? index;
    setText(
      chars.slice(Math.min(first, index), Math.max(first, index) + 1).join(""),
    );
    setStart(start === null ? index : null);
  }
  async function change(remove?: Pending) {
    setBusy(true);
    setError("");
    try {
      if (remove) {
        await request("flags/" + remove.id, "DELETE");
        setStatus("Removed " + remove.selection);
      } else {
        const saved = await request<Pending>("flags", "POST", {
          session,
          example_id: example.id,
          selection: text.trim(),
        });
        setStatus("Flagged " + saved.selection);
      }
      await cache.invalidateQueries({ queryKey: [path] });
      if (!remove) dialog.current?.close();
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className={kanji ? "kanji-example" : "example"}>
      <div className="flag-heading">
        {kanji ? (
          <div lang="ja">
            <span ref={sentence}>
              {example.japanese.split(kanji).map((part, index) => (
                <Fragment key={example.japanese.slice(0, index)}>
                  {index > 0 && <mark>{kanji}</mark>}
                  {part}
                </Fragment>
              ))}
            </span>
            {example.reading && <small>{example.reading}</small>}
          </div>
        ) : (
          <b>Example sentence</b>
        )}
        {session && (
          <button
            type="button"
            onMouseDown={(e) => e.preventDefault()}
            onClick={show}
          >
            <Flag size={14} /> Flag word
          </button>
        )}
      </div>
      {!kanji && (
        <span ref={sentence} lang="ja">
          {example.japanese}
        </span>
      )}
      {!session && !kanji && example.reading && (
        <small lang="ja">{example.reading}</small>
      )}
      {example.english}
      <small role="status">{status}</small>
      <dialog
        className="flag-dialog"
        ref={dialog}
        aria-label="Flag a word"
        onClose={() => setOpen(false)}
        onCancel={(e) => {
          if (busy) e.preventDefault();
        }}
      >
        <div className="flag-heading">
          <strong>Flag a word</strong>
          <button
            type="button"
            disabled={busy}
            aria-label="Close"
            onClick={() => dialog.current?.close()}
          >
            <X size={16} />
          </button>
        </div>
        <p>
          Tap the first and last characters, or type a word from the sentence.
        </p>
        <div className="flag-characters" lang="ja">
          {chars.map((char, i) => (
            <button
              type="button"
              // biome-ignore lint/suspicious/noArrayIndexKey: fixed sentence positions
              key={i}
              aria-pressed={start === i}
              onClick={() => pick(i)}
            >
              {char}
            </button>
          ))}
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void change();
          }}
        >
          <input
            aria-label="Selected word"
            placeholder="Selected word"
            value={text}
            onChange={(e) => {
              setText(e.target.value);
              setStart(null);
            }}
          />
          <button
            className="primary"
            type="submit"
            disabled={
              busy || !text.trim() || !example.japanese.includes(text.trim())
            }
          >
            Save flag
          </button>
        </form>
        {error && <p role="alert">{error}</p>}
        {pending.isError && <p role="alert">Could not load existing flags.</p>}
        {!!pending.data?.length && <p>Pending for this sentence</p>}
        {pending.data?.map((item) => (
          <div className="flag-heading" key={item.id}>
            <strong>
              {item.selection} {item.deck && " · " + item.deck}
            </strong>
            <button type="button" disabled={busy} onClick={() => change(item)}>
              Remove
            </button>
          </div>
        ))}
      </dialog>
    </div>
  );
}
