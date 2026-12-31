import { useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { chapterName, type Deck, request, type Word } from "./api";

export function DeckReader({ deck }: { deck: Deck }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        disabled={!deck.total}
        onClick={() => {
          setOpen(true);
          dialog.current?.showModal();
        }}
      >
        Read
      </button>
      <dialog
        className="reader"
        ref={dialog}
        aria-label={"Read " + deck.name}
        onClose={() => setOpen(false)}
      >
        <header>
          <h2>{deck.name}</h2>
          <button type="button" onClick={() => dialog.current?.close()}>
            Close
          </button>
        </header>
        <p>Read at your own pace. No ratings or changes to your schedule.</p>
        {open && <Pages deck={deck} />}
      </dialog>
    </>
  );
}

function Pages({ deck }: { deck: Deck }) {
  const [range, select] = useState("");
  const [index, go] = useState(0);
  const path = "decks/" + deck.id + "/reader" + range;
  const list = useQuery({
    queryKey: [path],
    queryFn: () => request<{ id: string; unseen: boolean }[]>(path),
    refetchOnWindowFocus: false,
  });
  const cards = list.data ?? [];
  const position = Math.min(index, Math.max(0, cards.length - 1));
  const current = cards[position];
  const url = "vocabulary/" + current?.id;
  const detail = useQuery({
    queryKey: [url],
    queryFn: () => request<Word>(url),
    enabled: !!current,
  });
  const w = detail.data;
  return (
    <>
      {deck.chapters?.length ? (
        <select
          aria-label="Reading range"
          value={range}
          onChange={(e) => {
            select(e.target.value);
            go(0);
          }}
        >
          <option value="">Whole deck · New words first</option>
          {deck.chapters.map(({ part, unit }) => (
            <option
              key={part + ":" + unit}
              value={"?part=" + part + "&unit=" + unit}
            >
              {chapterName(part, unit)}
            </option>
          ))}
        </select>
      ) : null}
      {list.isError || detail.isError ? (
        <button
          type="button"
          onClick={() => void (list.isError ? list : detail).refetch()}
        >
          Retry loading
        </button>
      ) : list.isPending ? (
        <p>Loading…</p>
      ) : !current ? (
        <p>No words in this range.</p>
      ) : (
        <>
          <div className="reader-content" aria-live="polite">
            {w ? (
              <>
                <small>{current.unseen ? "New" : "Previously studied"}</small>
                <h2 lang="ja">{w.word}</h2>
                <div lang="ja">{w.reading}</div>
                <strong>{w.meanings.join(" · ")}</strong>
                {w.examples.map((e) => (
                  <section key={e.id}>
                    <div lang="ja">{e.japanese}</div>
                    {e.reading && <small lang="ja">{e.reading}</small>}
                    <div>{e.english}</div>
                  </section>
                ))}
                {w.notes && <p>{w.notes}</p>}
              </>
            ) : (
              "Loading…"
            )}
          </div>
          <div className="reader-nav">
            <button
              type="button"
              disabled={!position}
              onClick={() => go(position - 1)}
            >
              Previous
            </button>
            <span>
              {position + 1} / {cards.length}
            </span>
            <button
              type="button"
              className="primary"
              disabled={position + 1 >= cards.length}
              onClick={() => go(position + 1)}
            >
              Next
            </button>
          </div>
        </>
      )}
    </>
  );
}
