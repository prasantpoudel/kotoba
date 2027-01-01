import { VideoSources } from "./video-sources";
import { KanjiAnswer, kanjiInfo } from "./kanji-card";
import { StudyExamples } from "./example-flag";
import { useState, useEffect, useRef } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  chapterName,
  type Due,
  type Word,
  ratings,
  request,
  useSave,
} from "./api";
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
  read,
  exit,
  edit,
  editing,
}: {
  session: string;
  read?: () => void;
  exit: () => void;
  edit: (w: Word) => void;
  editing: boolean;
}) {
  const cache = useQueryClient(),
    save = useSave(),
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
  const [mode, part, unit] = (d?.scope || "study").split(":");
  const w = d?.word,
    c = d?.card;
  const kanji = w && kanjiInfo(w);
  const learning = d?.phase === "learn";
  const practicing = d?.phase === "practice";
  const visible = learning || shown;
  const examples = d?.show_examples !== false;
  const promptInEnglish = c?.kind === "Production" && !learning;
  const choices = learning
    ? [
        ["later", "Need more time"],
        ["known", "Already know"],
        ["learned", "Learned it"],
      ]
    : practicing && shown
      ? [
          ["forgot", "Forgot"],
          ["almost", "Almost"],
          ["rate", "Remembered"],
        ]
      : null;
  // biome-ignore lint/correctness/useExhaustiveDependencies: reset when the card or its version changes.
  useEffect(() => {
    time.current = Date.now();
    reveal(false);
  }, [c?.card_id, c?.version, d?.phase, d?.batch?.step]);
  async function advance(endpoint: "reviews" | "learn", body: unknown) {
    const result = await request<{ due?: Due }>(
      endpoint + "?include_due=true",
      "POST",
      body,
    );
    // Older servers still require the separate due request.
    if (!result.due) {
      await cache.invalidateQueries();
      return;
    }
    await cache.cancelQueries({ queryKey: [path] });
    cache.setQueryData([path], result.due);
    await cache.invalidateQueries({
      predicate: (query) => query.queryKey[0] !== path,
    });
  }
  async function act(action: string, n = 0) {
    if (lock.current) return;
    lock.current = true;
    setError("");
    try {
      if (action === "rate" && d && c)
        await advance("reviews", {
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
      else if (
        d?.batch &&
        c &&
        ["learned", "known", "later", "forgot", "almost"].includes(action)
      )
        await advance("learn", {
          session,
          card: c.card_id,
          token: d.token,
          step: d.batch.step,
          action,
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
      if (e.key === " " && !learning) {
        if ((e.target as HTMLElement).closest(".reading-check")) return;
        e.preventDefault();
        reveal(true);
      }
      if (e.key === "e") edit(w);
      if (/^[1-4]$/.test(e.key)) {
        const n = Number(e.key);
        if (choices) {
          const choice = choices[n - 1];
          if (choice) void act(choice[0], n);
        } else if (shown) void act("rate", n);
      }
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
          {mode === "chapter" || mode === "through"
            ? (mode === "through" ? "Through " : "Only ") +
              chapterName(Number(part), Number(unit))
            : w?.decks.join(" · ") || "Study session"}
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
          {read && (
            <button type="button" onClick={read}>
              Read more words
            </button>
          )}
        </section>
      ) : (
        <>
          <progress value={d.done} max={d.done + d.remaining} />
          <div className="workspace">
            <div className="panel flash">
              <article>
                {d.batch && (
                  <div className="learn-phase">
                    <b>
                      {learning ? "Learn" : practicing ? "Practice" : "Review"}
                    </b>
                    <span>
                      {learning
                        ? d.batch.learning + " to learn"
                        : d.batch.remaining + " left"}{" "}
                      · Batch of {d.batch.size}
                    </span>
                  </div>
                )}
                <small>
                  {w.decks.join(" · ") || "All words"} / {c.kind}
                </small>
                <h1
                  lang="ja"
                  className={
                    promptInEnglish ? "english" : kanji ? "kanji-face" : ""
                  }
                >
                  {promptInEnglish ? w.meanings.join(", ") : w.word}
                </h1>
                {!visible &&
                  !promptInEnglish &&
                  /\p{Script=Han}/u.test(w.word) &&
                  w.reading.trim() && (
                    <ReadingCheck
                      key={JSON.stringify([
                        c.card_id,
                        c.version,
                        w.reading,
                        d.batch?.step,
                      ])}
                      reading={w.reading}
                      alternatives={kanji?.accepted}
                    />
                  )}
                {visible && (
                  <>
                    {kanji ? (
                      <>
                        {promptInEnglish && (
                          <h2 className="kanji-face" lang="ja">
                            {w.word}
                          </h2>
                        )}
                        <KanjiAnswer
                          word={examples ? w : { ...w, examples: [] }}
                          info={kanji}
                          session={session}
                        />
                      </>
                    ) : (
                      <>
                        <h2>
                          {promptInEnglish && w.word + " "}
                          {w.reading}
                        </h2>
                        <h3>{w.meanings.join(" · ")}</h3>
                        <small>{w.part_of_speech}</small>
                        {examples && (
                          <StudyExamples
                            examples={w.examples}
                            session={session}
                          />
                        )}
                        {w.notes && <p className="notes">{w.notes}</p>}
                      </>
                    )}

                    <VideoSources sources={w.sources} />
                    <WordHistory key={w.id} word={w} edit={edit} />
                  </>
                )}
                {!visible &&
                  !practicing &&
                  examples &&
                  !kanji &&
                  !promptInEnglish &&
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
                {choices ? (
                  <>
                    <p className="learn-help">
                      {learning
                        ? "Read at your own pace. This step won’t count as a review."
                        : "Forgot shows the explanation. Almost repeats the card. Remembered records Good."}
                    </p>
                    <div className="learn-actions">
                      {choices.map(([action, label], i) => (
                        <button
                          key={action}
                          type="button"
                          className={i === 2 ? "primary" : ""}
                          onClick={() => act(action, i + 1)}
                        >
                          <kbd>{i + 1}</kbd>
                          {label}
                        </button>
                      ))}
                    </div>
                  </>
                ) : !shown ? (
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
              {learning || practicing ? (
                <>
                  <h3>{learning ? "First look" : "Recall practice"}</h3>
                  <p>
                    {learning
                      ? "Study the reading and meaning. Already know takes you to regular rating. Need more time puts this word at the end of the learning group."
                      : "Try to recall the answer before you reveal it. Only a successful recall starts the review schedule."}
                  </p>
                </>
              ) : (
                <>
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
                </>
              )}
              <hr />
              <h3>Shortcuts</h3>
              <p>
                {learning
                  ? "1–3 to choose"
                  : practicing
                    ? "Space to reveal · 1–3 to choose"
                    : "Space to reveal · 1–4 to rate"}
              </p>
              <p>E to edit · Z to undo</p>
            </aside>
          </div>
        </>
      )}
    </main>
  );
}
