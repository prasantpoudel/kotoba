import { KanjiAnswer, kanjiInfo } from "./kanji-card";
import { StudyExample } from "./example-flag";
import { useState, useEffect, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { type Due, type Word, ratings, request, useSave } from "./api";
import { WordHistory } from "./word-history";
import { ReadingCheck } from "./reading-check";
import { Undo2, X } from "lucide-react";
const duration = (n: number) =>
  n < 60
    ? n + "s"
    : n < 3600
      ? n / 60 + "m"
      : n < 86400
        ? n / 3600 + "h"
        : n / 86400 + "d";
export function Study({
  session,
  exit,
  edit,
  editing,
}: {
  session: string;
  exit: () => void;
  edit: (w: Word) => void;
  editing: boolean;
}) {
  const save = useSave(),
    [shown, reveal] = useState(false),
    lock = useRef(false),
    time = useRef(Date.now()),
    [error, setError] = useState("");
  const path = "due?session=" + session;
  const {
    data: d,
    refetch,
    isError,
  } = useQuery({
    queryKey: [path],
    queryFn: () => request<Due>(path),
    refetchOnWindowFocus: false,
    refetchInterval: (q) => (q.state.data?.word ? false : 15000),
  });
  const w = d?.word,
    c = d?.card;
  const kanji = w && kanjiInfo(w);
  // biome-ignore lint/correctness/useExhaustiveDependencies: reset when the card or its version changes.
  useEffect(() => {
    time.current = Date.now();
    reveal(false);
  }, [c?.card_id, c?.version]);
  async function act(action: string, n = 0) {
    if (lock.current) return;
    lock.current = true;
    setError("");
    try {
      if (action === "rate" && d && c)
        await save("reviews", {
          key: crypto.randomUUID
            ? crypto.randomUUID()
            : "10000000-1000-4000-8000-100000000000".replace(/[018]/g, (c) =>
                (
                  Number(c) ^
                  (crypto.getRandomValues(new Uint8Array(1))[0] &
                    (15 >> (Number(c) / 4)))
                ).toString(16),
              ),
          session,
          version: c.version,
          token: d.token,
          card: c.card_id,
          rating: n,
          interval: d.intervals[n - 1],
          duration: Math.min(86400000, Date.now() - time.current),
        });
      else await save(action);
      reveal(false);
      if (action.endsWith("finish")) exit();
    } catch (e) {
      setError(String(e));
      await refetch();
    } finally {
      lock.current = false;
    }
  }
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (
        editing ||
        document.querySelector("dialog[open]") ||
        e.repeat ||
        e.metaKey ||
        e.ctrlKey ||
        (e.target as HTMLElement).closest(
          "input,textarea,select,[contenteditable]",
        )
      )
        return;
      if (e.key === "Escape") exit();
      if (e.key === "z" && d?.done) void act("undo?session=" + session);
      if (!w) return;
      if (e.key === " ") {
        if ((e.target as HTMLElement).closest(".reading-check")) return;
        e.preventDefault();
        reveal(true);
      }
      if (e.key === "e") edit(w);
      if (shown && /^[1-4]$/.test(e.key)) void act("rate", Number(e.key));
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });
  return (
    <main className="study">
      <header>
        <button type="button" onClick={exit}>
          <X /> Exit
        </button>
        <div className="sessiontitle">
          {w?.decks.join(" · ") || "Study session"}
          <small>
            {d?.done || 0} reviewed · {d?.remaining || 0} left
          </small>
        </div>
        <button
          type="button"
          disabled={!d?.done}
          onClick={() => act("undo?session=" + session)}
        >
          <Undo2 /> Undo
        </button>
      </header>
      {error && <p role="alert">{error}</p>}
      {isError ? (
        <button type="button" onClick={() => refetch()}>
          Connection lost · Retry
        </button>
      ) : !d ? (
        <p>Preparing cards…</p>
      ) : !w || !c ? (
        <section>
          <h1>All caught up</h1>
          <p>
            {d.done} reviews · {Math.round(d.elapsed / 1000)} seconds
          </p>
          <p>
            {d.next
              ? "Next card " + new Date(d.next).toLocaleString()
              : "Add vocabulary to study more."}
          </p>
          <button
            type="button"
            className="primary"
            onClick={() => act("sessions/" + session + "/finish")}
          >
            Finish session
          </button>
        </section>
      ) : (
        <>
          <progress value={d.done} max={d.done + d.remaining} />
          <div className="workspace">
            <div className="panel flash">
              <article>
                <small>
                  {w.decks.join(" · ") || "All words"} / {c.kind}
                </small>
                <h1
                  lang="ja"
                  className={
                    c.kind === "Production"
                      ? "english"
                      : kanji
                        ? "kanji-face"
                        : ""
                  }
                >
                  {c.kind === "Production" ? w.meanings.join(", ") : w.word}
                </h1>
                {!shown &&
                  c.kind !== "Production" &&
                  /\p{Script=Han}/u.test(w.word) &&
                  w.reading.trim() && (
                    <ReadingCheck
                      key={JSON.stringify([c.card_id, c.version, w.reading])}
                      reading={w.reading}
                      alternatives={kanji?.accepted}
                    />
                  )}
                {shown && (
                  <>
                    {kanji ? (
                      <>
                        {c.kind === "Production" && (
                          <h2 className="kanji-face" lang="ja">
                            {w.word}
                          </h2>
                        )}
                        <KanjiAnswer word={w} info={kanji} session={session} />
                      </>
                    ) : (
                      <>
                        <h2>
                          {c.kind === "Production" && w.word + " "}
                          {w.reading}
                        </h2>
                        <h3>{w.meanings.join(" · ")}</h3>
                        <small>{w.part_of_speech}</small>
                        {w.examples.map((x) => (
                          <StudyExample
                            key={x.id}
                            example={x}
                            session={session}
                          />
                        ))}
                        {w.notes && <p className="notes">{w.notes}</p>}
                      </>
                    )}
                    <WordHistory key={w.id} word={w} edit={edit} />
                  </>
                )}
                {!shown &&
                  !kanji &&
                  c.kind !== "Production" &&
                  w.examples[0] && <p>{w.examples[0].japanese}</p>}
              </article>
              <footer>
                <div className="row">
                  <button type="button" onClick={() => edit(w)}>
                    Edit
                  </button>
                  {["bury", "suspend"].map((a) => (
                    <button
                      type="button"
                      key={a}
                      onClick={() => act("cards/" + c.card_id + "/" + a)}
                    >
                      {a === "bury" ? "Bury" : "Suspend"}
                    </button>
                  ))}
                </div>
                {!shown ? (
                  <button
                    type="button"
                    className="primary wide"
                    onClick={() => reveal(true)}
                  >
                    Show answer
                  </button>
                ) : (
                  <div className="grade">
                    {ratings.map((r, i) => (
                      <button
                        type="button"
                        key={r}
                        onClick={() => act("rate", i + 1)}
                      >
                        <kbd>{i + 1}</kbd>
                        {r} · {duration(d.intervals[i])}
                      </button>
                    ))}
                  </div>
                )}
              </footer>
            </div>
            <aside className="panel">
              <h3>Session progress</h3>
              <p>
                {d.done} / {d.done + d.remaining} cards
              </p>
              <progress value={d.done} max={d.done + d.remaining} />
              <small>
                {d.new} new · {d.reviews} review · {d.learning} learning
              </small>
              <hr />
              <h3>FSRS metrics</h3>
              {[
                [
                  "Retrievability",
                  d.recall == null ? "—" : Math.round(d.recall * 100) + "%",
                ],
                [
                  "Stability",
                  c.snapshot?.stability
                    ? c.snapshot.stability.toFixed(1) + " days"
                    : "—",
                ],
                ["Difficulty", c.snapshot?.difficulty?.toFixed(1) ?? "—"],
                ["Total reviews", c.repetitions],
              ].map(([label, v]) => (
                <div className="shortcut" key={label}>
                  {label}
                  <b>{v}</b>
                </div>
              ))}
              <hr />
              <h3>Shortcuts</h3>
              <p>Space to reveal · 1–4 to rate</p>
              <p>E to edit · Z to undo</p>
            </aside>
          </div>
        </>
      )}
    </main>
  );
}
