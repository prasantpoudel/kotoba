import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { KanjiAnswer, kanjiInfo } from "./kanji-card";
import { StudyExample } from "./example-flag";
import { useQuery } from "@tanstack/react-query";
import { chapterName, type Deck, request, type Word } from "./api";

export function DeckReader({ deck, exit }: { deck: Deck; exit: () => void }) {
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
  const kanji = w && kanjiInfo(w);
  function move(delta: number) {
    const next = position + delta;
    if (next < 0 || next >= cards.length) return;
    go(next);
    window.scrollTo(0, 0);
  }
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (
        e.defaultPrevented ||
        e.altKey ||
        e.ctrlKey ||
        e.metaKey ||
        e.shiftKey ||
        (e.target instanceof Element &&
          e.target.closest("input,textarea,select,[contenteditable]"))
      )
        return;
      if (e.key === "Escape") exit();
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
        e.preventDefault();
        move(e.key === "ArrowRight" ? 1 : -1);
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });
  return (
    <main className="study reader" aria-label={"Read " + deck.name}>
      <header>
        <button type="button" onClick={exit}>
          <X /> Exit
        </button>
        <div className="sessiontitle">
          {deck.name}
          <small>Read · No ratings</small>
        </div>
        <span>
          {current ? position + 1 : 0} / {cards.length}
        </span>
      </header>
      <progress value={current ? position + 1 : 0} max={cards.length || 1} />
      <div className="workspace">
        <div className="panel flash">
          <article aria-live="polite">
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
            <div>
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
              ) : w ? (
                <>
                  <small>{current.unseen ? "New" : "Previously studied"}</small>
                  <h1 lang="ja" className={kanji ? "kanji-face" : ""}>
                    {w.word}
                  </h1>
                  {kanji ? (
                    <KanjiAnswer word={w} info={kanji} />
                  ) : (
                    <>
                      <h2 lang="ja">{w.reading}</h2>
                      <h3>{w.meanings.join(" · ")}</h3>
                      <small>{w.part_of_speech}</small>
                      {w.examples.map((example) => (
                        <StudyExample key={example.id} example={example} />
                      ))}
                      {w.notes && <p className="notes">{w.notes}</p>}
                    </>
                  )}
                </>
              ) : (
                "Loading…"
              )}
            </div>
          </article>
          <footer className="reader-nav">
            <button type="button" disabled={!position} onClick={() => move(-1)}>
              ← Previous
            </button>
            <button
              type="button"
              className="primary"
              disabled={position + 1 >= cards.length}
              onClick={() => move(1)}
            >
              Next →
            </button>
          </footer>
        </div>
        <aside className="panel">
          <h3>Reading progress</h3>
          <p>
            {current ? position + 1 : 0} / {cards.length} words
          </p>
          <progress
            value={current ? position + 1 : 0}
            max={cards.length || 1}
          />
          <hr />
          <h3>Read at your own pace</h3>
          <p>
            Use ← and → to move between words. Reading won’t change your review
            schedule or chapter locks.
          </p>
        </aside>
      </div>
    </main>
  );
}
