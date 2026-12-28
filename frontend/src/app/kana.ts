export function hiragana(text: string) {
  return text
    .normalize("NFKC")
    .trim()
    .replace(/[ァ-ヶヽヾ]/g, (kana) =>
      String.fromCharCode(kana.charCodeAt(0) - 0x60),
    );
}

export function compareReading(input: string, reading: string) {
  const typed = Array.from(hiragana(input));
  const target = Array.from(hiragana(reading));
  const limit = Math.min(typed.length, target.length);
  let left = 0,
    right = 0;
  while (left < limit && typed[left] === target[left]) left++;
  // Don't count a repeated kana twice when the lengths differ.
  while (
    left + right < limit &&
    typed[typed.length - right - 1] === target[target.length - right - 1]
  )
    right++;

  const end = typed.length - right;
  return {
    prefix: typed.slice(0, left).join(""),
    mismatch:
      typed.slice(left, end).join("") +
      "＿".repeat(Math.max(0, target.length - typed.length)),
    suffix: typed.slice(end).join(""),
  };
}
