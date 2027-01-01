import { VideoSources } from "./video-sources";
import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { KanjiAnswer, kanjiInfo } from "./kanji-card";
import { StudyExamples } from "./example-flag";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { chapterName, type Deck, request, type Word } from "./api";

function saved(key: string) {
  try {
    return localStorage.getItem(key) ?? "";
  } catch {
    return "";
  }
}

function chapterRange(part: number, unit: number) {
  return "?part=" + part + "&unit=" + unit;
}

export function DeckReader({ deck, exit }: { deck: Deck; exit: () => void }) {
  const bookmark = "kotoba.reader." + deck.id;
  const [range, select] = useState(() => {
    const last = saved(bookmark);
    return deck.chapters?.some((c) => chapterRange(c.part, c.unit) === last)
      ? last
      : "";
  });
  const [wordId, go] = useState(() => saved(bookmark + ".word" + range));
  function remember(nextRange: string, id: string) {
    try {
      localStorage.setItem(bookmark, nextRange);
      if (id) localStorage.setItem(bookmark + ".word" + nextRange, id);
    } catch {
      // Storage may be disabled. Keep navigation available for this visit.
    }
  }
  const path = "decks/" + deck.id + "/reader" + range;
  const list = useQuery({
    queryKey: [path],
    queryFn: () => request<{ id: string; unseen: boolean }[]>(path),
    refetchOnWindowFocus: false,
  });
  const cards = list.data ?? [];
  const position = Math.max(
    0,
    cards.findIndex((card) => card.id === wordId),
  );
  const current = cards[position];
  useEffect(() => {
    if (current && !list.isFetching && current.id !== wordId) {
      go(current.id);
      remember(range, current.id);
    }
  });
  const url = "vocabulary/" + current?.id;
  const detail = useQuery({
    queryKey: [url],
    queryFn: () => request<Word>(url),
    enabled: !!current,
    staleTime: 30000,
    refetchOnWindowFocus: false,
  });
  const w = detail.data;
  const kanji = w && kanjiInfo(w);
  function move(delta: number) {
    const next = position + delta;
    if (next < 0 || next >= cards.length) return;
    go(cards[next].id);
    remember(range, cards[next].id);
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
          <small>Read · Ungraded</small>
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
                  const nextRange = e.target.value;
                  select(nextRange);
                  go(saved(bookmark + ".word" + nextRange));
                  remember(nextRange, "");
                }}
              >
                <option value="">Whole deck · New words first</option>
                {deck.chapters.map(({ part, unit }) => (
                  <option
                    key={part + ":" + unit}
                    value={chapterRange(part, unit)}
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
                      <StudyExamples examples={w.examples} />
                      {w.notes && <p className="notes">{w.notes}</p>}
                      <VideoSources sources={w.sources} />
                    </>
                  )}
                </>
              ) : (
                "Loading…"
              )}
            </div>
          </article>
          {w && <ReaderActions key={w.id} word={w} deck={deck} />}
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
            Use ← and → to move between words. Add to SRS puts this word in
            Study all due, even after today’s limit. Choose I know this to skip
            it for chapter progress and review it later.
          </p>
        </aside>
      </div>
    </main>
  );
}

function ReaderActions({ word, deck }: { word: Word; deck: Deck }) {
  const [days, setDays] = useState(30);
  const cache = useQueryClient();
  const key = ["vocabulary/" + word.id];
  const change = useMutation({
    mutationFn: (delay: number | null) =>
      request<Word>("decks/" + deck.id + "/reader/" + word.id, "POST", {
        days: delay,
        expected: word.reader_due ?? null,
      }),
    onSuccess: (updated) => {
      cache.setQueryData(key, updated);
      void cache.invalidateQueries({
        predicate: ({ queryKey }) =>
          /^(decks$|due\b|statistics\b|vocabulary\?)/.test(String(queryKey[0])),
      });
    },
    onError: () => void cache.invalidateQueries({ queryKey: key }),
  });
  if (!deck.srs_enabled && !word.reader_due)
    return (
      <p className="reader-actions">Resume this deck to schedule words.</p>
    );
  const due = word.reader_due && new Date(word.reader_due);
  return (
    <div className="reader-actions">
      {due ? (
        <>
          <span role="status">
            {due.getTime() <= Date.now()
              ? "Queued in Study all due"
              : "Review on " + due.toLocaleDateString()}
          </span>
          <button
            type="button"
            disabled={change.isPending}
            onClick={() => change.mutate(null)}
          >
            Undo schedule
          </button>
        </>
      ) : (
        <>
          <button
            type="button"
            className="primary"
            disabled={change.isPending}
            onClick={() => change.mutate(0)}
          >
            {" "}
            {word.cards.some((c) => c.state !== 0)
              ? "Review now"
              : "Add to SRS"}
          </button>
          <div className="row">
            <button
              type="button"
              disabled={change.isPending}
              onClick={() => change.mutate(days)}
            >
              I know this
            </button>
            <select
              aria-label="Review again in"
              value={days}
              disabled={change.isPending}
              onChange={(e) => setDays(Number(e.target.value))}
            >
              {[7, 30, 90].map((d) => (
                <option value={d} key={d}>
                  In {d} days
                </option>
              ))}
            </select>
          </div>
        </>
      )}
      {word.decks.length > 1 && (
        <small>Applies across all decks containing this word.</small>
      )}
      {change.isError && <small role="alert">{change.error.message}</small>}
    </div>
  );
}
