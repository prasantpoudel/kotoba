import { useState } from "react";
import { compareReading, hiragana } from "./kana";

export function ReadingCheck({
  reading,
  alternatives = [],
}: {
  reading: string;
  alternatives?: string[];
}) {
  const [input, setInput] = useState("");
  const [checked, setChecked] = useState(false);
  const [draft, setDraft] = useState<string | null>(null);
  const [rejected, setRejected] = useState(false);
  function commit(value: string) {
    const kana = hiragana(value);
    const invalid = /[^ぁ-ゖゝゞー]/u.test(kana);
    setRejected(invalid);
    setChecked(false);
    if (!invalid) setInput(kana);
  }
  const result = checked
    ? compareReading(
        input,
        alternatives.find((r) => hiragana(r) === hiragana(input)) ?? reading,
      )
    : null;

  return (
    <div className="reading-check">
      <div className="row">
        <input
          lang="ja"
          aria-label="Your reading"
          placeholder="Type in hiragana"
          autoComplete="off"
          spellCheck={false}
          enterKeyHint="done"
          autoCorrect="off"
          autoCapitalize="none"
          value={draft ?? input}
          onCompositionStart={(event) => {
            setChecked(false);
            setRejected(false);
            setDraft(event.currentTarget.value);
          }}
          onCompositionEnd={(event) => {
            setDraft(null);
            commit(event.currentTarget.value);
          }}
          onChange={(event) => {
            if (draft !== null) setDraft(event.target.value);
            else commit(event.target.value);
          }}
          onKeyDown={(event) => {
            // Safari can end composition just before the confirming Enter.
            if (
              event.key === "Enter" &&
              !event.nativeEvent.isComposing &&
              event.nativeEvent.keyCode !== 229 &&
              draft === null &&
              input
            ) {
              event.preventDefault();
              setChecked(true);
            }
          }}
        />
        <button
          type="button"
          disabled={!input && !draft}
          onClick={() => {
            setRejected(false);
            setChecked(true);
          }}
        >
          Check
        </button>
      </div>
      <div role="status">
        {rejected && (
          <small>
            Use hiragana only. If your keyboard converts to kanji, turn off Live
            Conversion.
          </small>
        )}
        {result && (
          <>
            <div lang="ja" className="kana-result">
              {result.prefix}
              <span>{result.mismatch}</span>
              {result.suffix}
            </div>
            <small>
              {!result.mismatch
                ? "Correct"
                : result.prefix || result.suffix
                  ? "Partial match · Try again"
                  : "No match · Try again"}
            </small>
          </>
        )}
      </div>
    </div>
  );
}
