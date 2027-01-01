import { expect, test } from "@playwright/test";

test("study one chapter, through a chapter, or the entire deck", async ({
  page,
  request,
}) => {
  const name = "JLPT N2 - Speed Master Vocabulary " + Date.now();
  const created = await request.post("/api/v1/decks", { data: { name } });
  expect(created.ok()).toBeTruthy();
  const entries = ["01", "02", "03", ""].map((unit, index) => ({
    word: "例" + index + name.slice(-8),
    reading: "れい",
    meanings: ["example"],
    tags: unit ? ["speed-master", "part-01", "unit-" + unit] : [],
  }));
  const result = await request.post("/api/v1/imports/add", {
    data: { deck: name, entries },
  });
  expect(result.ok()).toBeTruthy();
  await page.goto("/");
  await page
    .getByRole("button", { name: "Decks", exact: true })
    .first()
    .click();
  const deck = page.locator(".line").filter({ hasText: name });
  const range = deck.getByRole("combobox", { name: "Study range for " + name });
  const study = deck.getByRole("button", { name: /Study/ });
  await expect(deck.getByText("Chapter study")).toBeVisible();
  await expect(range).toBeHidden();
  await study.click();
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(range).toBeHidden();
  await study.click();
  await expect(range).toHaveValue("through:1:1");
  const second = range.locator('option[value="chapter:1:2"]');
  await expect(second).toBeDisabled();
  await expect(range.locator('option[value="through:1:2"]')).toBeDisabled();
  await page.getByRole("button", { name: "Start study" }).click();
  await page.getByRole("button", { name: "Learned it" }).click();
  await page.getByRole("button", { name: "Show answer" }).click();
  await page.getByRole("button", { name: "Remembered" }).click();
  await expect(page.getByText("All caught up")).toBeVisible();
  await page.getByRole("button", { name: "Exit" }).click();
  await study.click();
  await expect(second).toBeEnabled();
  await expect(range.locator('option[value="chapter:1:3"]')).toBeDisabled();
  await range.selectOption("chapter:1:2");
  await page.getByRole("button", { name: "Start study" }).click();
  await expect(page.locator("article h1")).toHaveText(entries[1].word);
  await expect(page.locator(".sessiontitle")).toContainText(
    "Only Part 1 · Chapter 2",
  );
  await expect(page.locator(".sessiontitle")).toContainText("1 left");
  await page.getByRole("button", { name: "Exit" }).click();
  await study.click();
  await range.selectOption("through:1:2");
  await page.getByRole("button", { name: "Start study" }).click();
  await expect(page.locator(".sessiontitle")).toContainText(
    "Through Part 1 · Chapter 2",
  );
  await expect(page.locator(".sessiontitle")).toContainText("1 left");
  await page.getByRole("button", { name: "Exit" }).click();
  await study.click();
  await range.selectOption("study");
  await page.getByRole("button", { name: "Start study" }).click();
  await expect(page.locator(".sessiontitle")).toContainText("2 left");
});

test("read even with zero daily allowance without grading or unlocking", async ({
  page,
  request,
}) => {
  const name = "Reader " + Date.now();
  const created = await request.post("/api/v1/decks", {
    data: { name, daily_new_limit: 0 },
  });
  const { id } = await created.json();
  const entries = [1, 2].map((i) => ({
    word: "読む" + name + i,
    reading: "よむ",
    meanings: ["to read"],
    tags: ["chapter-0" + i],
    examples: [
      {
        japanese: "本を読む。",
        reading: "ほんをよむ。",
        english: "I read a book.",
      },
    ],
  }));
  expect(
    (
      await request.post("/api/v1/imports/add", {
        data: { deck: name, entries },
      })
    ).ok(),
  ).toBeTruthy();
  const snapshot = async () =>
    (await (await request.get("/api/v1/decks")).json()).find(
      (d: { id: string }) => d.id === id,
    );
  const before = await snapshot();
  expect(before.chapters[1].locked).toBe(true);
  await page.goto("/");
  await page
    .getByRole("button", { name: "Decks", exact: true })
    .first()
    .click();
  await page
    .locator(".line")
    .filter({ hasText: name })
    .getByRole("button", { name: "Read", exact: true })
    .click();
  const reader = page.getByRole("main", { name: "Read " + name });
  await expect(reader).toContainText("I read a book.");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.keyboard.press("ArrowLeft");
  await expect(reader).toContainText("1 / 2");
  await page.keyboard.press("ArrowRight");
  await expect(reader).toContainText("2 / 2");
  await page.keyboard.press("ArrowLeft");
  await expect(reader).toContainText("1 / 2");
  await reader.getByRole("button", { name: "Next" }).click();
  await reader.getByRole("button", { name: "Previous" }).click();
  await page.keyboard.press("ArrowRight");
  await expect(reader).toContainText("2 / 2");
  const lastWord = await reader.locator("article h1").innerText();
  await reader.getByLabel("Reading range").selectOption({ label: "Chapter 2" });
  await expect(reader).toContainText(entries[1].word);
  await expect(reader).toContainText("ほんをよむ。");
  await page.reload();
  await page
    .getByRole("button", { name: "Decks", exact: true })
    .first()
    .click();
  const read = page
    .locator(".line")
    .filter({ hasText: name })
    .getByRole("button", { name: "Read", exact: true });
  await read.click();
  await expect(reader.getByLabel("Reading range")).toHaveValue(
    "?part=0&unit=2",
  );
  await expect(reader.locator("article h1")).toHaveText(entries[1].word);
  await reader.getByLabel("Reading range").selectOption("");
  await expect(reader).toContainText("2 / 2");
  await reader.getByRole("button", { name: "Exit" }).click();
  await read.click();
  await expect(reader.locator("article h1")).toHaveText(lastWord);
  await expect(reader).toContainText("2 / 2");
  await reader.getByRole("button", { name: "Exit" }).click();
  await page
    .locator(".line")
    .filter({ hasText: name })
    .getByRole("button", { name: /Study/ })
    .click();
  await page.getByRole("button", { name: "Start study" }).click();
  await page.getByRole("button", { name: "Read more words" }).click();
  await expect(reader).toContainText("I read a book.");
  expect(await snapshot()).toEqual(before);
});

test("queue or postpone a reader word after the daily limit", async ({
  page,
  request,
}) => {
  const name = "Schedule " + Date.now();
  const deck = await (
    await request.post("/api/v1/decks", { data: { name, daily_new_limit: 0 } })
  ).json();
  await request.post("/api/v1/vocabulary", {
    data: { word: name, reading: "ご", meanings: ["word"], decks: [name] },
  });
  await page.goto("/");
  await page
    .getByRole("button", { name: "Decks", exact: true })
    .first()
    .click();
  await page
    .locator(".line")
    .filter({ hasText: name })
    .getByRole("button", { name: "Read", exact: true })
    .click();
  const reader = page.getByRole("main", { name: "Read " + name });
  const queue = async () =>
    (await (await request.get("/api/v1/due/cards?deck=" + deck.id)).json())
      .remaining;
  await reader.getByLabel("Review again in").selectOption("90");
  await reader.getByRole("button", { name: "I know this" }).click();
  await expect(reader).toContainText("Review on");
  expect(await queue()).toBe(0);
  await reader.getByRole("button", { name: "Undo schedule" }).click();
  await reader.getByRole("button", { name: "Add to SRS" }).click();
  await expect(reader).toContainText("Queued in Study all due");
  expect(await queue()).toBe(1);
  await reader.getByRole("button", { name: "Undo schedule" }).click();
  await expect(
    reader.getByRole("button", { name: "Add to SRS" }),
  ).toBeVisible();
  expect(await queue()).toBe(0);
});
