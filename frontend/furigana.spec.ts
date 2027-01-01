import { expect, test } from "@playwright/test";
import { alignReading } from "./src/app/furigana";

test("aligns compounds and okurigana, avoiding ambiguous readings", () => {
  expect(
    alignReading("データを削除した。", "でーたをさくじょした。")?.map(
      (x) => x.annotation,
    ),
  ).toEqual(["", "さくじょ", ""]);
  expect(alignReading("古い家", "ふるいいえ")).toBeNull();
  expect(alignReading("学校", "")).toBeNull();
});

test("furigana preference follows the reader into study without changing flagged words", async ({
  page,
}) => {
  const deck = {
    id: "d",
    name: "Furigana test",
    total: 1,
    fresh: 1,
    srs_enabled: true,
  };
  const word = {
    id: "w",
    word: "本",
    reading: "ほん",
    decks: [deck.name],
    meanings: ["book"],
    cards: [],
    examples: [
      {
        id: "example",
        japanese: "本を探した。",
        reading: "ほんをさがした。",
        english: "I looked for a book.",
      },
    ],
  };
  const routes: Record<string, unknown> = {
    decks: [deck],
    "decks/d/reader": [word],
    "vocabulary/w": word,
    sessions: { id: "test" },
    "due?session=test": {
      phase: "learn",
      word,
      card: { card_id: "card", kind: "Recognition" },
      remaining: 1,
    },
    flags: [],
  };
  await page.route("**/api/v1/**", (route) => {
    const path = route.request().url().split("/api/v1/")[1];
    const result = routes[path] ?? routes[path.split("?")[0]];
    return result ? route.fulfill({ json: result }) : route.continue();
  });
  await page.goto("/");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true }).first();
  await button("Decks").click();
  await button("Read").click();
  await expect(page.locator(".example rt")).toHaveText(["ほん", "さが"]);
  await button("Furigana").click();
  await expect(page.locator(".example rt")).toHaveCount(0);
  await button("Exit").click();
  await page
    .locator(".line")
    .filter({ hasText: deck.name })
    .getByRole("button", { name: /Study/ })
    .click();
  await expect(button("Furigana")).toHaveAttribute("aria-pressed", "false");
  await button("Furigana").click();
  await page
    .locator(".example > span")
    .evaluate((el) => window.getSelection()?.selectAllChildren(el));
  await button("Flag word").click();
  await expect(page.getByLabel("Selected word")).toHaveValue("本を探した。");
});
