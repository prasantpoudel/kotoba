import { ExportWords } from "./export-words";
import { useState } from "react";
import { BarChart, Bar, ResponsiveContainer, XAxis, Tooltip } from "recharts";
import {
  type Stats,
  type Deck,
  states,
  ratings,
  useData,
  useSave,
  request,
  kinds,
} from "./api";
export function Heatmap({ s }: { s: Stats }) {
  const [months, setMonths] = useState(3);
  // Use the last study day from the server, including its configured reset time.
  const last = s.activity.at(-1);
  const end = new Date(last?.date ?? 0);
  const year = end.getUTCFullYear();
  const month = end.getUTCMonth() - months;
  const monthEnd = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  const cutoff = new Date(
    Date.UTC(year, month, Math.min(end.getUTCDate(), monthEnd)),
  )
    .toISOString()
    .slice(0, 10);
  const days = s.activity.filter((day) => day.date > cutoff),
    total = days.reduce((sum, day) => sum + day.count, 0),
    peak = Math.max(1, ...days.map((d) => d.count));
  return (
    <section className="panel heat">
      <div className="row">
        <h3>Consistency</h3>
        <select
          aria-label="Consistency range"
          value={months}
          onChange={(event) => setMonths(Number(event.target.value))}
        >
          {[3, 6, 9, 12].map((n) => (
            <option key={n} value={n}>
              {n === 12 ? "1 year" : n + " months"}
            </option>
          ))}
        </select>
      </div>
      <p>
        {total.toLocaleString()} reviews over the last {days.length} days ·
        Current streak: {s.streak} days
      </p>
      <div className="calendar">
        {days.map((d, i) => (
          <div
            key={d.date}
            title={d.date + " · " + d.count + " reviews"}
            style={{
              backgroundColor: d.count
                ? "color-mix(in srgb,var(--accent) " +
                  (25 + (75 * d.count) / peak) +
                  "%, var(--track))"
                : "var(--track)",
            }}
          >
            {i % 7 === 0 && new Date(d.date).getUTCDate() <= 7 && (
              <small>
                {new Date(d.date).toLocaleString("en", {
                  month: "short",
                  timeZone: "UTC",
                })}
              </small>
            )}
          </div>
        ))}
      </div>
      <small className="legend">
        Less{" "}
        {[0, 1, 2, 3, 4].map((i) => (
          <i key={i} style={{ opacity: 0.2 + i * 0.2 }} />
        ))}{" "}
        More
      </small>
    </section>
  );
}
export function Forecast({ data }: { data: Stats["forecast"] }) {
  const max = Math.max(1, ...data.map((x) => x.count));
  return (
    <>
      <h3>Upcoming Forecast</h3>
      <div className="bars">
        {data.map((x) => (
          <div key={x.date} title={x.date}>
            <small>{x.count}</small>
            <i style={{ height: Math.max(3, (54 * x.count) / max) }} />
            <small>
              {new Date(x.date).toLocaleString("en", {
                weekday: "short",
                timeZone: "UTC",
              })}
            </small>
          </div>
        ))}
      </div>
    </>
  );
}
export function Analytics({ decks }: { decks: Deck[] }) {
  const [days, set] = useState(30),
    [deck, filter] = useState("");
  const s = useData<Stats>(
    "statistics?days=" + days + (deck ? "&deck=" + deck : ""),
  );
  return (
    <>
      <header>
        <div>
          <h1>Statistics</h1>
          <p>Learning activity, retention and FSRS performance</p>
        </div>
        <div className="row">
          <select value={days} onChange={(e) => set(+e.target.value)}>
            {[1, 7, 30, 90, 365].map((n) => (
              <option value={n} key={n}>
                {n} days
              </option>
            ))}
          </select>
          <select onChange={(e) => filter(e.target.value)}>
            <option value="">All decks</option>
            {decks.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
        </div>
      </header>
      {s && (
        <>
          <div className="metrics">
            {[
              ["Review accuracy", s.accuracy === null ? "—" : s.accuracy + "%"],
              ["Total reviews", s.total],
              ["Study time", s.minutes + " min"],
              ["New words", s.fresh],
            ].map(([label, n]) => (
              <section className="panel" key={label}>
                <h3>{label}</h3>
                <strong>{n}</strong>
              </section>
            ))}
          </div>
          <div className="pair">
            <section className="panel">
              <h3>Review volume</h3>
              <p>Daily reviews over the last {days} days</p>
              <ResponsiveContainer width="100%" height={180}>
                <BarChart data={s.activity}>
                  <XAxis
                    dataKey="date"
                    tickFormatter={(v) => v.slice(5)}
                    tickLine={false}
                    minTickGap={25}
                  />
                  <Tooltip contentStyle={{ background: "var(--panel)" }} />
                  <Bar
                    isAnimationActive={false}
                    dataKey="count"
                    fill="var(--accent)"
                    radius={3}
                  />
                </BarChart>
              </ResponsiveContainer>
            </section>
            <section className="panel">
              <h3>Card state distribution</h3>
              <p>Active cards by current FSRS state</p>
              {states.map((v, i) => (
                <div key={v}>
                  {v} · {s.states[i]}
                  <progress
                    value={s.states[i]}
                    max={s.states.reduce((a, b) => a + b, 0) || 1}
                  />
                </div>
              ))}
            </section>
          </div>
          <div className="thirds">
            <section className="panel">
              <Forecast data={s.forecast} />
            </section>
            <section className="panel">
              <h3>Answer ratings</h3>
              {ratings.map((r, i) => (
                <div key={r}>
                  {r} · {s.ratings[i]}
                  <progress value={s.ratings[i]} max={s.total || 1} />
                </div>
              ))}
            </section>
            <section className="panel">
              <h3>Streak & retention</h3>
              <strong>{s.streak} days</strong>
              <p>Longest streak · {s.longest} days</p>
              <p>
                Learning accuracy ·{" "}
                {s.learning === null ? "—" : s.learning + "%"}
              </p>
              <p>
                Mature retention · {s.mature === null ? "—" : s.mature + "%"}
              </p>
            </section>
          </div>
          <section className="panel">
            <h3>Difficult words</h3>
            {!s.hard.length && (
              <p>Review cards to see difficulty and lapses here.</p>
            )}
            {s.hard.map((w) => (
              <p key={w.card_id} className="difficult-word">
                <b lang="ja">
                  {w.word} ({w.reading})
                </b>
                {w.meanings?.length > 0 && <span> — {w.meanings.join(" · ")}</span>}{" "}
                <small>
                  {w.lapses} {w.lapses === 1 ? "lapse" : "lapses"} · difficulty{" "}
                  {w.difficulty}
                </small>
              </p>
            ))}
          </section>
        </>
      )}
    </>
  );
}
type Config = Record<string, string | number | boolean | string[] | number[]>;
type BackupConfig = {
  bucket: string;
  region: string;
  object_prefix: string;
  endpoint_url: string;
  interval_days: number;
  credentials_configured: boolean;
  manual_backup_status: "not_run" | "queued" | "running" | "completed" | "failed";
  manual_backup_error: string | null;
  manual_backup_archive: string | null;
  manual_backup_completed_at: string | null;
};
export function Preferences({
  developerMode,
  onDeveloperModeChange,
}: {
  developerMode: boolean;
  onDeveloperModeChange: (enabled: boolean) => void;
}) {
  const p = useData<Config>("settings"),
    backup = useData<BackupConfig>("backup-settings"),
    save = useSave(),
    [message, set] = useState(""),
    [section, setSection] = useState<"study" | "backups">("study");
  return (
    <>
      <header>
        <div>
          <h1>Settings</h1>
          <p>Manage your review schedule, backups and preferences</p>
        </div>
        <div className="row">
          <button
            type="button"
            onClick={() =>
              (localStorage.theme = document.documentElement.classList.toggle(
                "dark",
              )
                ? "dark"
                : "light")
            }
          >
            Switch theme
          </button>
          <button
            form={section === "study" ? "preferences" : "backup-settings"}
            type="submit"
            className="primary"
          >
            {section === "study" ? "Save changes" : "Save backup settings"}
          </button>
        </div>
      </header>
      <p role="status">{message}</p>
      <label className="panel developer-mode">
        <span>
          <strong>Developer mode</strong>
          <small>Show the Lineage page in this browser.</small>
        </span>
        <input
          type="checkbox"
          role="switch"
          aria-checked={developerMode}
          aria-label="Developer mode"
          checked={developerMode}
          onChange={(event) => onDeveloperModeChange(event.target.checked)}
        />
      </label>
      <div className="settings-tabs" role="tablist" aria-label="Settings sections">
        <button
          type="button"
          role="tab"
          aria-selected={section === "study"}
          onClick={() => {
            setSection("study");
            set("");
          }}
        >
          Study
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={section === "backups"}
          onClick={() => {
            setSection("backups");
            set("");
          }}
        >
          Backups
        </button>
      </div>
      <div className="pair">
        {p && section === "study" && (
          <form
            id="preferences"
            className="panel settings"
            key={JSON.stringify(p)}
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                const data = new FormData(e.currentTarget),
                  out: Record<string, unknown> = {};
                for (const [k, v] of Object.entries(p))
                  out[k] =
                    k === "types"
                      ? data.getAll(k)
                      : typeof v === "boolean"
                        ? data.has(k)
                        : Array.isArray(v)
                          ? JSON.parse(String(data.get(k)))
                          : data.get(k);
                await save("settings", out, "PUT");
                set("Saved");
              } catch (e) {
                set(String(e));
              }
            }}
          >
            <h3>Study schedule & daily limits</h3>
            {Object.entries(p).map(([k, v]) => (
              <fieldset key={k}>
                <legend id={`setting-${k}`}>
                  {
                    (
                      {
                        reset: "Reset hour",
                        new: "Daily new words",
                        reviews: "Daily reviews",
                        retention: "Desired retention",
                        maximum: "Maximum interval (days)",
                        introduce: "Introduce new words before testing",
                        batch_size: "Learning batch size (1–30)",
                        practice: "Practice after introductions",
                        show_examples: "Show examples on study cards",
                        learning: "Learning steps (minutes)",
                        relearning: "Relearning steps (minutes)",
                        bury: "Bury siblings",
                        types: "Enabled card types",
                        parameters: "FSRS parameters",
                        timezone: "Time zone",
                      } as Record<string, string>
                    )[k]
                  }
                </legend>
                {k === "types" ? (
                  kinds.map((t) => (
                    <label key={t}>
                      <input
                        name={k}
                        type="checkbox"
                        value={t}
                        defaultChecked={(v as string[]).includes(t)}
                      />
                      {t}
                    </label>
                  ))
                ) : typeof v === "boolean" ? (
                  <input
                    aria-labelledby={`setting-${k}`}
                    type="checkbox"
                    name={k}
                    defaultChecked={v}
                  />
                ) : (
                  <input
                    aria-labelledby={`setting-${k}`}
                    name={k}
                    type={k === "batch_size" ? "number" : "text"}
                    min={k === "batch_size" ? 1 : undefined}
                    max={k === "batch_size" ? 30 : undefined}
                    required={k === "batch_size"}
                    defaultValue={
                      Array.isArray(v) ? JSON.stringify(v) : String(v)
                    }
                  />
                )}
              </fieldset>
            ))}
            <button type="submit" className="primary">
              Save settings
            </button>
            <p>{message}</p>
          </form>
        )}
        {section === "backups" && backup && (
          <form
            id="backup-settings"
            className="panel settings"
            key={JSON.stringify(backup)}
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                const data = new FormData(e.currentTarget);
                await save(
                  "backup-settings",
                  {
                    bucket: data.get("bucket"),
                    region: data.get("region"),
                    object_prefix: data.get("object_prefix"),
                    endpoint_url: data.get("endpoint_url"),
                    interval_days: Number(data.get("interval_days")),
                    access_key_id: data.get("access_key_id"),
                    secret_access_key: data.get("secret_access_key"),
                    session_token: data.get("session_token"),
                    clear_credentials: data.has("clear_credentials"),
                  },
                  "PUT",
                );
                set("Backup settings saved");
              } catch (e) {
                set(String(e));
              }
            }}
          >
            <h3>S3 backup destination</h3>
            <p>
              Leave the bucket empty to keep backups local. Uploads start as
              soon as a bucket is configured, then follow your selected interval.
            </p>
            <label>
              S3 bucket
              <input name="bucket" defaultValue={backup.bucket} />
            </label>
            <label>
              AWS region
              <input name="region" defaultValue={backup.region} required />
            </label>
            <label>
              Object prefix
              <input name="object_prefix" defaultValue={backup.object_prefix} />
            </label>
            <label>
              S3 endpoint URL (optional)
              <input
                name="endpoint_url"
                type="url"
                defaultValue={backup.endpoint_url}
              />
            </label>
            <label>
              Backup interval (days)
              <input
                name="interval_days"
                type="number"
                min={1}
                max={365}
                defaultValue={backup.interval_days}
                required
              />
            </label>
            <h3>AWS credentials</h3>
            <p>
              {backup.credentials_configured
                ? "Access keys are saved encrypted. Leave these fields empty to keep them."
                : "Access keys are optional when the server has an AWS role or credential provider configured."}
            </p>
            <label>
              Access key ID
              <input name="access_key_id" autoComplete="off" />
            </label>
            <label>
              Secret access key
              <input
                name="secret_access_key"
                type="password"
                autoComplete="new-password"
              />
            </label>
            <label>
              Session token (optional)
              <input
                name="session_token"
                type="password"
                autoComplete="new-password"
              />
            </label>
            {backup.credentials_configured && (
              <label>
                <input name="clear_credentials" type="checkbox" />
                Remove saved AWS credentials
              </label>
            )}
            <section className="panel instant-backup">
              <h3>Instant backup</h3>
              <p>
                Run a backup now using the saved settings. It will be saved
                locally and uploaded to S3 when a bucket is configured.
              </p>
              <p role="status">
                {backup.manual_backup_status === "not_run"
                  ? "No instant backup has run yet."
                  : `Last request: ${backup.manual_backup_status.replace("_", " ")}`}
                {backup.manual_backup_archive &&
                  ` · ${backup.manual_backup_archive}`}
                {backup.manual_backup_completed_at &&
                  ` · ${new Date(backup.manual_backup_completed_at).toLocaleString()}`}
              </p>
              {backup.manual_backup_error && (
                <p role="alert">{backup.manual_backup_error}</p>
              )}
              <button
                type="button"
                className="primary"
                disabled={
                  backup.manual_backup_status === "queued" ||
                  backup.manual_backup_status === "running"
                }
                onClick={async () => {
                  try {
                    await save("backup-settings/run", {}, "POST");
                    set("Backup queued");
                  } catch (e) {
                    set(String(e));
                  }
                }}
              >
                {backup.manual_backup_status === "queued" ||
                backup.manual_backup_status === "running"
                  ? "Backup running…"
                  : "Run backup now"}
              </button>
            </section>
            <button type="submit" className="primary">
              Save backup settings
            </button>
          </form>
        )}
        <div>
          <section className="panel">
            <h3>Study profile</h3>
            <p>Personal library · Self-hosted</p>
          </section>
          <section className="panel">
            <h3>Keyboard shortcuts</h3>
            {[
              ["Show answer", "Space"],
              ["Again / Hard / Good / Easy", "1, 2, 3, 4"],
              ["Undo rating", "Z"],
              ["Edit word", "E"],
              ["Exit session", "Esc"],
            ].map(([action, key]) => (
              <div className="shortcut" key={key}>
                {action}
                <kbd>{key}</kbd>
              </div>
            ))}
          </section>
          <section className="panel">
            <h3>Backup and restore</h3>
            <a href="/api/v1/backup" download>
              Download full backup
            </a>
            <label>
              Restore a trusted Kotoba JSON backup (up to 10 MB)
              <input
                type="file"
                accept=".json"
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  if (
                    f &&
                    f.size <= 10000000 &&
                    confirm("Replace all current data with this backup?")
                  ) {
                    await save("restore", JSON.parse(await f.text()));
                    location.reload();
                  }
                }}
              />
            </label>
          </section>
        </div>
      </div>
    </>
  );
}
type Preview = {
  row_number: number;
  word: string;
  reading: string;
  duplicate: boolean;
}[];
export function Transfer() {
  const [file, set] = useState({ format: "json", content: "" }),
    [preview, show] = useState<Preview>([]),
    [mode, choose] = useState("merge"),
    [message, msg] = useState(""),
    save = useSave();
  return (
    <details>
      <summary>Import and export</summary>
      <a href="/template.csv" download>
        CSV template
      </a>
      <a href="/example.json" download>
        Example JSON
      </a>
      <ExportWords label="Export words" />
      <input
        type="file"
        accept=".csv,.json"
        onChange={async (e) => {
          show([]);
          msg("");
          const f = e.target.files?.[0];
          if (!f) return;
          if (f.size > 4000000) return msg("Limit 4 MB");
          const data = {
            format: f.name.toLowerCase().endsWith(".csv") ? "csv" : "json",
            content: await f.text(),
            filename: f.name,
          };
          set(data);
          show(await request<Preview>("imports/preview", "POST", data));
        }}
      />
      {preview.length > 0 && (
        <>
          <p>
            {preview.length} rows · {preview.filter((w) => w.duplicate).length}{" "}
            duplicates
          </p>
          <div className="max-h-48 overflow-auto">
            {preview.map((w) => (
              <p key={w.row_number}>
                {w.word} · {w.reading} {w.duplicate ? "· duplicate" : ""}
              </p>
            ))}
          </div>
          <select value={mode} onChange={(e) => choose(e.target.value)}>
            {["merge", "skip", "update"].map((m) => (
              <option value={m} key={m}>
                {m === "skip"
                  ? "Skip duplicates and add missing deck links"
                  : m === "merge"
                    ? "Merge new meanings, examples and links"
                    : "Replace matching vocabulary"}
              </option>
            ))}
          </select>
          <button
            type="button"
            className="primary"
            onClick={async () => {
              const r = await save<{
                saved: number;
                inserted: number;
                updated: number;
                linked_to_deck: number;
                skipped: number;
                ambiguous_rows: number[];
              }>("imports/confirm", {
                ...file,
                mode,
              });
              show([]);
              msg(
                [
                  r.saved + " words saved",
                  r.inserted + " new",
                  r.updated + " updated",
                  r.linked_to_deck + " linked to decks",
                  r.skipped + " skipped",
                  ...(r.ambiguous_rows.length
                    ? [
                        "Ambiguous rows left unchanged: " +
                          r.ambiguous_rows.join(", "),
                      ]
                    : []),
                ].join(" · "),
              );
            }}
          >
            Confirm import
          </button>
        </>
      )}
      <p>{message}</p>
    </details>
  );
}
