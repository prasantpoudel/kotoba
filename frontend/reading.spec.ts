import { expect, test } from "@playwright/test";
import { compareReading } from "./src/app/kana";

test("matches non-overlapping kana at both ends", () => {
  for (const [input, prefix, mismatch, suffix] of [
    ["ｶﾞｯｺｳ", "がっこう", "", ""],
    ["がっかい", "がっ", "かい", ""],
    ["きっこう", "", "き", "っこう"],
    ["がつこう", "が", "つ", "こう"],
    ["がこう", "が", "＿", "こう"],
    ["がっここう", "がっこ", "こ", "う"],
    ["あいえお", "", "あいえお", ""],
  ]) {
    expect(compareReading(input, "がっこう")).toEqual({
      prefix,
      mismatch,
      suffix,
    });
  }
  expect(compareReading("か", "カカ")).toEqual({
    prefix: "か",
    mismatch: "＿",
    suffix: "",
  });
});

test("checks kana locally without revealing or grading the card", async ({
  page,
}) => {
  const writes: string[] = [];
  await page.route("**/api/v1/**", (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname.split("/").pop();
    if (req.method() !== "GET") writes.push(path || "");
    if (path === "sessions") return route.fulfill({ json: { id: "practice" } });
    if (path === "due" && req.url().includes("session="))
      return route.fulfill({
        json: {
          done: 0,
          remaining: 1,
          intervals: [60, 120, 300, 600],
          card: { kind: "Reading", card_id: "1", version: 1 },
          word: {
            word: "旅行",
            reading: "りょこう",
            meanings: ["travel"],
            decks: [],
            examples: [],
          },
        },
      });
    return route.fulfill({ json: path === "decks" ? [] : null });
  });
  await page.goto("/");
  await page
    .getByRole("button", { name: "Study", exact: true })
    .first()
    .click();
  const input = page.getByLabel("Your reading");
  const check = page.getByRole("button", { name: "Check", exact: true });
  const feedback = page.locator(".reading-check [role=status]");
  await expect(check).toBeDisabled();
  await input.fill("り");
  await input.dispatchEvent("compositionstart");
  await input.fill("り旅行");
  await expect(input).toHaveValue("り旅行");
  await input.dispatchEvent("compositionend", { data: "旅行" });
  await expect(input).toHaveValue("り");
  await expect(feedback).toContainText("Use hiragana only");
  await input.fill("旅行");
  await expect(input).toHaveValue("り");
  await input.fill("リョコウ");
  await expect(input).toHaveValue("りょこう");
  await input.fill("りゅうこう");
  await input.dispatchEvent("keydown", { key: "Enter", isComposing: true });
  await expect(feedback).toBeEmpty();
  await input.press("Enter");
  await expect(feedback.locator(".kana-result")).toHaveText("りゅうこう");
  await expect(feedback.locator("span")).toHaveText("ゅう");
  await expect(feedback).toContainText("Partial match");
  await expect(page.locator("article")).not.toContainText("りょこう");
  await input.fill("りょこう");
  await expect(feedback).toBeEmpty();
  await check.click();
  await check.press("Space");
  await expect(feedback).toContainText("Correct");
  await expect(page.locator("article")).not.toContainText("travel");
  expect(writes).toEqual(["sessions"]);
  await page.getByRole("button", { name: "Show answer" }).click();
  await expect(input).toHaveCount(0);
  await expect(page.locator("article")).toContainText("travel");
});

test("kanji cards accept either reading and reveal example words only on demand", async ({
  page,
}) => {
  await page.route("**/api/v1/**", (route) => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith("/sessions"))
      return route.fulfill({ json: { id: "practice" } });
    if (url.searchParams.has("session"))
      return route.fulfill({
        json: {
          done: 0,
          remaining: 1,
          intervals: [60, 120, 300, 600],
          card: { kind: "Recognition", card_id: "k1", version: 0 },
          word: {
            id: "w",
            word: "軍",
            reading: "ぐん",
            meanings: ["army"],
            decks: ["JLPT N2 Kanji"],
            tags: ["kanji"],
            notes: "On'yomi: グン; Kun'yomi: いくさ. Source: dictionary.",
            examples: [
              {
                id: "a",
                japanese: "軍隊",
                reading: "ぐんたい",
                english: "troops",
              },
              {
                id: "b",
                japanese: "軍の庭",
                reading: "いくさのにわ",
                english: "battlefield (archaic)",
              },
            ],
          },
        },
      });
    return route.fulfill({
      json:
        url.pathname.endsWith("/decks") || url.pathname.endsWith("/flags")
          ? []
          : null,
    });
  });
  await page.goto("/");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true }).first();
  await button("Study").click();
  await expect(page.locator(".kanji-face")).toHaveText("軍");
  await expect(page.locator("article")).not.toContainText("軍隊");
  for (const value of ["いくさ", "ぐん"]) {
    await page.getByLabel("Your reading").fill(value);
    await button("Check").click();
    await expect(page.locator(".reading-check [role=status] small")).toHaveText(
      "Correct",
    );
  }
  await button("Show answer").click();
  await expect(page.locator(".kanji-answer dd")).toHaveText(["グン", "いくさ"]);
  await expect(page.locator(".kanji-example mark")).toHaveText(["軍", "軍"]);
  await expect(page.locator(".kanji-example").first()).toContainText(
    "ぐんたい",
  );
  await expect(page.locator(".kanji-example").last()).toContainText(
    "battlefield (archaic)",
  );
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await button("Flag word").click();
  await expect(
    page.getByRole("textbox", { name: "Selected word" }),
  ).toHaveValue("軍隊");
});
