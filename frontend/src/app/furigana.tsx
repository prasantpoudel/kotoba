import { Fragment } from "react";

const kanjiRun = /[\p{Script=Han}々〇0-9０-９]+/u;
function kana(text: string) {
  return text
    .normalize("NFC")
    .replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 96));
}

// Match kana between kanji groups. Keep the full reading separate if multiple
// alignments are possible, since guessing can attach kana to the wrong word.
export function alignReading(text: string, reading: string) {
  const parts = text.split(new RegExp("(" + kanjiRun.source + ")", "u"));
  const sound = kana(reading).replace(/\s/g, "");
  const fixed = parts.map((p) => kana(p).replace(/\s/g, ""));
  const memo = new Map<string, string[][]>();
  function match(i: number, pos: number): string[][] {
    if (i === parts.length) return pos === sound.length ? [[]] : [];
    const key = i + ":" + pos;
    const cached = memo.get(key);
    if (cached) return cached;
    const results: string[][] = [];
    if (i % 2 === 0) {
      if (sound.startsWith(fixed[i], pos))
        return match(i + 1, pos + fixed[i].length);
    } else {
      for (let end = pos + 1; end <= sound.length; end++) {
        if (!/[ぁ-ゖー]/.test(sound[end - 1])) break;
        for (const tail of match(i + 1, end)) {
          results.push([sound.slice(pos, end), ...tail]);
        }
        if (results.length > 1) break;
      }
    }
    memo.set(key, results);
    return results;
  }
  const matches = match(0, 0);
  if (matches.length !== 1) return null;
  return parts.map((base, i) => ({
    base,
    annotation: i % 2 ? matches[0][(i - 1) / 2] : "",
  }));
}

export function Sentence({
  text,
  reading,
  kanji,
}: {
  text: string;
  reading: string;
  kanji?: string;
}) {
  const parts = reading ? alignReading(text, reading) : null;
  function highlight(base: string) {
    if (!kanji) return base;
    return base.split(kanji).map((part, i) => (
      <Fragment key={base.slice(0, i)}>
        {i > 0 && <mark>{kanji}</mark>}
        {part}
      </Fragment>
    ));
  }
  if (!parts)
    return (
      <>
        {highlight(text)}
        {reading && <small className="sentence-reading">{reading}</small>}
      </>
    );
  return parts.map(({ base, annotation }, i) => (
    // biome-ignore lint/suspicious/noArrayIndexKey: immutable sentence fragments
    <Fragment key={i}>
      {annotation ? (
        <ruby>
          {highlight(base)}
          <rt>{annotation}</rt>
        </ruby>
      ) : (
        base
      )}
    </Fragment>
  ));
}
