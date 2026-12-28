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
