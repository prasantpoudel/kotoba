"use client";
import {
  QueryClient,
  QueryClientProvider,
  useQueryClient,
} from "@tanstack/react-query";
import {
  CalendarDays,
  History,
  BookOpen,
  Layers,
  Book,
  ChartNoAxesColumn,
  Settings,
  SunMoon,
  Plus,
  Flame,
  Search,
  Timer,
} from "lucide-react";
import { useState, useEffect, useRef, useSyncExternalStore } from "react";
import {
  type Deck,
  type Due,
  type Stats,
  type Word,
  useData,
  request,
} from "./api";
import { Lineage } from "./lineage";
import { DeckReader } from "./deck-reader";
import { Study } from "./study";
import { Decks, Editor, Library } from "./library";
import { Analytics, Preferences, Transfer, Forecast, Heatmap } from "./tools";
const nav = [
  "Today",
  "Study",
  "Decks",
  "Vocabulary",
  "Statistics",
  "Lineage",
  "Settings",
];
function ConnectionNotice() {
  const client = useQueryClient();
  const cache = client.getQueryCache();
  const notice = useSyncExternalStore(
    (notify) => cache.subscribe(notify),
    () => {
      const q = cache
        .findAll({ type: "active" })
        .find(
          (q) => q.state.status === "error" || q.state.fetchStatus === "paused",
        );
      if (!q) return "";
      return [
        q.state.data === undefined
          ? "Couldn’t load data"
          : "Showing saved data",
        q.state.fetchStatus === "paused" ? "Offline" : q.state.error?.message,
      ].join(" · ");
    },
    () => "",
  );
  if (!notice) return null;
  return (
    <div role="alert" className="connection">
      <span>{notice}</span>
      <button
        type="button"
        onClick={() =>
          void client.refetchQueries({
            type: "active",
            predicate: (q) => q.state.status === "error",
          })
        }
      >
        Retry
      </button>
      <button type="button" onClick={() => location.reload()}>
        Reload
      </button>
    </div>
  );
}
function Home() {
  const [tab, set] = useState(0),
    [developerMode, setDeveloperMode] = useState(false),
    [small, toggle] = useState(false),
    [session, study] = useState(""),
    [studyDeck, setStudyDeck] = useState(""),
    [reader, setReader] = useState<Deck>(),
    [word, edit] = useState<Word | null | undefined>(),
    [error, msg] = useState(""),
    [query, search] = useState(""),
    [deck, filter] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const cache = useQueryClient();
  const opening = useRef(0);
  const [pending, wait] = useState(false);
  const decks = useData<Deck[]>("decks", !session) || [],
    d = useData<Due>("due", !session),
    s = useData<Stats>("statistics?days=366", !session && tab === 0);
  function open(i: number) {
    opening.current++;
    wait(false);
    study("");
    setReader(undefined);
    filter("");
    search("");
    set(i);
    window.scrollTo(0, 0);
  }
  function read(selected: Deck) {
    open(2);
    setReader(selected);
  }
  const activeDeck = decks.find((d) => d.id === studyDeck);
  function browse(id: string) {
    open(3);
    filter(id);
  }
  useEffect(() => {
    setDeveloperMode(localStorage.getItem("kotobaDeveloperMode") === "true");
    document.documentElement.classList.toggle(
      "dark",
      localStorage.theme !== "light",
    );
    function fail(e: PromiseRejectionEvent) {
      msg(String(e.reason));
    }
    function shortcut(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key === "k" && input.current) {
        e.preventDefault();
        input.current.focus();
      }
    }
    window.addEventListener("keydown", shortcut);
    window.addEventListener("unhandledrejection", fail);
    return () => {
      window.removeEventListener("keydown", shortcut);
      window.removeEventListener("unhandledrejection", fail);
    };
  }, []);
  function preload(i: number) {
    const path = (
      {
        3: "vocabulary?page=0",
        4: "statistics?days=30",
        5: "lineage?page=0",
        6: "settings",
      } as Record<number, string>
    )[i];
    if (path)
      void cache.prefetchQuery({
        queryKey: [path],
        queryFn: () => request(path),
        staleTime: 30000,
      });
  }
  async function start(id = "", scope = "study") {
    if (pending) return;
    const seq = ++opening.current;
    wait(true);
    try {
      const params = new URLSearchParams();
      if (id) params.set("deck", id);
      if (scope !== "study") params.set("scope", scope);
      const r = await request<{ id: string }>(
        "sessions" + (params.size ? "?" + params : ""),
        "POST",
      );
      if (seq !== opening.current) return;
      cache.removeQueries({ queryKey: ["due?session=" + r.id], exact: true });
      setStudyDeck(id);
      setReader(undefined);
      study(r.id);
      window.scrollTo(0, 0);
    } finally {
      if (seq === opening.current) wait(false);
    }
  }
  const date = d ? new Date() : null;
  return (
    <>
      {error && (
        <button type="button" className="alert" onClick={() => msg("")}>
          {error} ×
        </button>
      )}
      {word !== undefined && (
        <Editor word={word} close={() => edit(undefined)} decks={decks} />
      )}
      <div
        className={
          "shell" +
          (small ? " small" : "") +
          (session || reader ? " reviewing" : "")
        }
      >
        <nav>
          <button
            type="button"
            className="brand"
            aria-label="Toggle sidebar"
            onClick={() => toggle(!small)}
          >
            <i className="crane" aria-hidden="true" />
            <span>Kotoba</span>
          </button>
          {[
            CalendarDays,
            BookOpen,
            Layers,
            Book,
            ChartNoAxesColumn,
            developerMode ? History : null,
            Settings,
          ].map(
            (Icon, i) =>
              Icon && (
                <button
                  type="button"
                  key={nav[i]}
                  title={nav[i]}
                  aria-label={nav[i]}
                  onPointerEnter={() => preload(i)}
                  onFocus={() => preload(i)}
                  className={
                    (session || pending ? 1 : tab) === i ? "active" : ""
                  }
                  onClick={() =>
                    i === 1 ? (session ? undefined : start()) : open(i)
                  }
                >
                  <Icon />
                  <span>{nav[i]}</span>
                  {i === 0 && (
                    <small className="pill">{d?.remaining ?? 0}</small>
                  )}
                </button>
              ),
          )}
          <div className="profile">
            <b>L</b>
            <span>
              Learner<small>Personal library</small>
            </span>
            <button
              type="button"
              aria-label="Switch theme"
              onClick={() =>
                (localStorage.theme = document.documentElement.classList.toggle(
                  "dark",
                )
                  ? "dark"
                  : "light")
              }
            >
              <SunMoon />
            </button>
          </div>
        </nav>
        {pending ? (
          <main>
            <h2>Preparing cards…</h2>
          </main>
        ) : session ? (
          <Study
            session={session}
            read={activeDeck ? () => read(activeDeck) : undefined}
            editing={word !== undefined}
            edit={edit}
            exit={() => study("")}
          />
        ) : reader ? (
          <DeckReader deck={reader} exit={() => open(2)} />
        ) : (
          <main>
            {tab === 0 && (
              <>
                <header>
                  <div>
                    <h1>
                      {date
                        ? "Good " +
                          (date.getHours() < 12
                            ? "morning"
                            : date.getHours() < 18
                              ? "afternoon"
                              : "evening")
                        : "Welcome"}
                    </h1>
                    <p>
                      {date?.toLocaleDateString("en-US", {
                        weekday: "long",
                        month: "long",
                        day: "numeric",
                        year: "numeric",
                      })}
                    </p>
                  </div>
                  <div className="row">
                    <button
                      type="button"
                      aria-label="Add word"
                      onClick={() => edit(null)}
                    >
                      <Plus />
                      Quick Add
                    </button>
                    <form
                      className="search"
                      onSubmit={(e) => {
                        e.preventDefault();
                        set(3);
                      }}
                    >
                      <Search />
                      <input
                        ref={input}
                        placeholder="Search vocabulary…  ⌘K"
                        value={query}
                        onChange={(e) => search(e.target.value)}
                      />
                    </form>
                  </div>
                </header>
                {d && s ? (
                  <>
                    <div className="overview">
                      <section className="panel hero">
                        <h2>Start Daily Review</h2>
                        <p>
                          {d.reviews} reviews due · {d.new} new words ·{" "}
                          {d.learning} learning
                        </p>
                        <div className="row">
                          <button
                            type="button"
                            className="primary"
                            onClick={() => start()}
                          >
                            Start Review <Timer />
                            {Math.ceil(d.remaining / 5)} min
                          </button>
                          <small className="pill">FSRS active</small>
                        </div>
                      </section>
                      <section className="panel streak">
                        <h3>
                          Current Streak <Flame />
                        </h3>
                        <div>
                          <strong>{s.streak}</strong> days
                          <p>{s.activity.at(-1)?.count} reviews today</p>
                        </div>
                      </section>
                      <section className="panel">
                        <Forecast data={s.forecast} />
                      </section>
                    </div>
                    <Heatmap s={s} />
                  </>
                ) : (
                  <p>Loading today…</p>
                )}
                <Decks
                  compact
                  decks={decks}
                  start={start}
                  browse={browse}
                  read={read}
                />
              </>
            )}
            {tab === 2 && (
              <Decks decks={decks} start={start} browse={browse} read={read} />
            )}
            {tab === 3 && (
              <>
                <Library decks={decks} edit={edit} query={query} deck={deck} />
                <Transfer />
              </>
            )}
            {tab === 4 && <Analytics decks={decks} />}
            {tab === 5 && developerMode && <Lineage />}
            {tab === 6 && (
              <Preferences
                developerMode={developerMode}
                onDeveloperModeChange={(enabled) => {
                  localStorage.setItem("kotobaDeveloperMode", String(enabled));
                  setDeveloperMode(enabled);
                }}
              />
            )}
          </main>
        )}
      </div>
    </>
  );
}
export default function Page() {
  const [client] = useState(
    () => new QueryClient({ defaultOptions: { queries: { retry: 1 } } }),
  );
  return (
    <QueryClientProvider client={client}>
      <ConnectionNotice />
      <Home />
    </QueryClientProvider>
  );
}
