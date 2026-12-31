import type { Word } from "./api";
import { StudyExample } from "./example-flag";

function readings(value: string) {
  return value
    .split(/[、,]/)
    .map((r) => r.trim())
    .filter((r) => r && r !== "—");
}

export function kanjiInfo(word: Word) {
  if (!word.tags?.includes("kanji") || !/^\p{Script=Han}$/u.test(word.word))
    return null;
  // KANJIDIC imports store readings before the attribution in the notes.
  const match = word.notes?.match(
    /^On'yomi:\s*([^;]*);\s*Kun'yomi:\s*(.*?)(?:\.\s+|\.$|$)/,
  );
  const on = readings(match?.[1] ?? "");
  const kun = readings(match?.[2] ?? "");
  const notes = match ? word.notes.slice(match[0].length).trim() : word.notes;
  return {
    on,
    kun,
    notes,
    accepted: [...on, ...kun].map((r) => r.replace(/[.()-]/g, "")),
  };
}

export function KanjiAnswer({
  word,
  info,
  session,
}: {
  word: Word;
  info: NonNullable<ReturnType<typeof kanjiInfo>>;
  session?: string;
}) {
  const groups: [string, string[]][] = info.accepted.length
    ? [
        ["On’yomi", info.on],
        ["Kun’yomi", info.kun],
      ]
    : [["Reading", [word.reading]]];
  return (
    <div className="kanji-answer">
      <h3>{word.meanings.join(" · ")}</h3>
      <dl>
        {groups.map(([label, values]) =>
          values.length ? (
            <div key={label}>
              <dt>{label}</dt>
              <dd lang="ja">
                {values.map((v) => v.replace(/\.(.+)$/, "($1)")).join("、")}
              </dd>
            </div>
          ) : null,
        )}
      </dl>
      {word.examples.length > 0 && (
        <section>
          <h4>Examples</h4>
          {word.examples.map((example) => (
            <StudyExample
              key={example.id}
              example={example}
              session={session}
              kanji={word.word}
            />
          ))}
        </section>
      )}
      {info.notes &&
        (/^Sources?:/.test(info.notes) ? (
          <details>
            <summary>Sources</summary>
            <p>{info.notes}</p>
            {word.sources?.map((source) => (
              <p key={source}>{source}</p>
            ))}
          </details>
        ) : (
          <p className="notes">{info.notes}</p>
        ))}
    </div>
  );
}
