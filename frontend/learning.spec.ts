import { test, expect } from "@playwright/test";
test("create, study, resume, undo and transfer", async ({ page, request }) => {
  const name = "FE-" + Date.now(),
    word = "認証" + Date.now();
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true }).first();
  page.on("pageerror", (err) => console.log(err.message));
  page.on("response", (r) => {
    if (r.status() >= 400) console.log(r.status(), r.url());
  });
  await page.goto("/");
  await button("+ New deck").click();
  await page.getByPlaceholder("Deck name").fill(name);
  await button("Save deck").click();
  await expect(page.getByText(name, { exact: true })).toBeVisible();
  await button("Add word").click();
  await page.getByLabel("Japanese word").fill(word);
  await page
    .getByRole("textbox", { name: "Reading", exact: true })
    .fill("にんしょう");
  await page.getByLabel(/English meanings/).fill("Authentication");
  await page.getByLabel(/Decks ·/).fill(name);
  await button("Save word").click();
  await expect(button("Save word")).toHaveCount(0);
  const start = () =>
    page
      .locator(".line")
      .filter({ hasText: name })
      .getByRole("button", { name: /Study/ })
      .click();
  await start();
  await expect(page.getByText(word, { exact: true })).toBeVisible();
  await expect(page.getByText("Authentication", { exact: true })).toBeVisible();
  await expect(page.getByText("Learn", { exact: true })).toBeVisible();
  const refreshes: string[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname === "/api/v1/due")
      refreshes.push(request.method());
  });
  await page.keyboard.press("4");
  await page.getByRole("button", { name: /Learned it/ }).click();
  await expect(page.getByText("Practice", { exact: true })).toBeVisible();
  await expect(page.getByText("Authentication", { exact: true })).toHaveCount(
    0,
  );
  await page.keyboard.press("Space");
  await page.getByRole("button", { name: /Forgot/ }).click();
  await expect(page.getByText("Learn", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: /Learned it/ }).click();
  await button("Show answer").click();
  await page.getByRole("button", { name: /Almost/ }).click();
  await button("Show answer").click();
  await expect(page.getByText(/0 reviewed/)).toBeVisible();
  await page.getByRole("button", { name: /Remembered/ }).click();
  await expect(page.getByText("All caught up")).toBeVisible();
  await expect(page.getByText(/Next card/)).toBeVisible();
  expect(refreshes).toEqual([]);
  await page.reload();
  await start();
  await expect(page.getByText("All caught up")).toBeVisible();
  await button("Undo").click();
  await expect(page.getByText(word, { exact: true })).toBeVisible();
  await button("Exit").click();
  await button("Vocabulary").click();
  await page.getByText("Import and export").click();
  await page.locator("input[type=file]").setInputFiles("public/example.json");
  await button("Confirm import").click();
  await expect(page.getByText(/words saved/)).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  if (process.env.KOTOBA_TEST_RESTORE === "1") {
    const backup = await (await request.get("/api/v1/backup")).json();
    expect(
      (await request.post("/api/v1/restore", { data: backup })).ok(),
    ).toBeTruthy();
  }
});

test("navigation reuses fresh pages and starts study without dashboard refreshes", async ({
  page,
}) => {
  const calls: string[] = [];
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname;
    if (path.startsWith("/api/v1/")) calls.push(path.slice(8));
  });
  await page.goto("/");
  await expect(page.getByText("Consistency", { exact: true })).toBeVisible();
  const visit = async (name: string) =>
    page.getByRole("button", { name, exact: true }).first().click();
  for (const pass of [1, 2]) {
    await visit("Statistics");
    await expect(
      page.getByText("Review volume", { exact: true }),
    ).toBeVisible();
    await visit("Settings");
    await expect(page.getByText("Study schedule & daily limits")).toBeVisible();
    await visit("Today");
    await expect(page.locator(".heat")).toBeVisible();
    if (pass === 1) calls.length = 0;
  }
  expect(calls).toEqual([]);
  await visit("Study");
  await expect(page.locator(".study h1")).toBeVisible();
  expect(calls).toEqual(["sessions", "due"]);
  expect(errors).toEqual([]);
});

test("deck artwork persists and resets to the crane", async ({ page }) => {
  const name = "Art-" + Date.now();
  await page.goto("/");
  await page.getByRole("button", { name: "Decks", exact: true }).click();
  await page.getByRole("button", { name: "+ New deck" }).click();
  await page.getByPlaceholder("Deck name").fill(name);
  const cover = page
    .locator(".line")
    .filter({ hasText: name })
    .locator(".cover");
  await page
    .locator(".artwork input[type=file]")
    .setInputFiles("public/apple-touch-icon.png");
  await page.getByRole("button", { name: "Save deck" }).click();
  await expect(cover).toHaveCSS("background-image", /deck-images/);
  await page.reload();
  await expect(cover).toHaveCSS("background-image", /deck-images/);
  await page.getByRole("button", { name: "Decks", exact: true }).click();
  await page.getByRole("button", { name: "Edit " + name, exact: true }).click();
  await page.getByRole("button", { name: "Use crane logo" }).click();
  await page.getByRole("button", { name: "Save deck" }).click();
  await expect(cover).not.toHaveCSS("background-image", /deck-images/);
  await expect(cover).toHaveCSS("background-image", /crane.svg/);
});

test("Difficult words shows English meanings alongside the reading", async ({
  page,
  isMobile,
}) => {
  await page.route("**/api/v1/statistics?days=30", async (route) => {
    const response = await route.fetch();
    await route.fulfill({
      response,
      json: {
        ...(await response.json()),
        hard: [
          {
            card_id: "1",
            word: "復元",
            reading: "ふくげん",
            meanings: ["restoration", "recovery"],
            lapses: 2,
            difficulty: 7.5,
          },
        ],
      },
    });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Statistics", exact: true }).click();
  const row = page.locator("p").filter({ hasText: "復元" });
  await expect(row).toContainText("復元 (ふくげん) — restoration · recovery");
  await expect(row).toContainText("2 lapses · difficulty 7.5");
  const positions = await row.evaluate((element) =>
    Array.from(element.children, (child) => child.getClientRects()[0].top),
  );
  expect(Math.abs(positions[0] - positions[1])).toBeLessThan(5);
  if (!isMobile) expect(Math.abs(positions[0] - positions[2])).toBeLessThan(5);
  expect(await row.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(
    true,
  );
});

test("learn five words before practice and resume the same batch", async ({
  page,
  request,
}) => {
  const name = "Batch-" + Date.now();
  const deck = await request.post("/api/v1/decks", { data: { name } });
  expect(deck.ok()).toBeTruthy();
  const entries = ["軍", "～次第", "探索", "検索", "確認", "試験"].map(
    (word, i) => ({
      word,
      reading: ["ぐん", "しだい", "たんさく", "けんさく", "かくにん", "しけん"][
        i
      ],
      meanings: ["Meaning " + i],
      tags: i === 0 ? ["kanji"] : [],
      notes: i === 0 ? "On'yomi: グン; Kun'yomi: いくさ." : "Usage " + i,
      examples: [{ japanese: "例文" + i, english: "Example " + i }],
    }),
  );
  const imported = await request.post("/api/v1/imports/add", {
    data: { deck: name, entries },
  });
  expect(imported.ok()).toBeTruthy();
  const start = async () => {
    await page.goto("/");
    await page
      .locator(".line")
      .filter({ hasText: name })
      .getByRole("button", { name: /Study/ })
      .click();
  };
  await start();
  const seen = new Set<string>();
  for (let n = 5; n > 0; n--) {
    await expect(page.getByText(n + " to learn · Batch of 5")).toBeVisible();
    const word = await page.locator("article h1").innerText();
    seen.add(word);
    await expect(page.locator("article")).toContainText("Example ");
    await expect(page.getByRole("button", { name: "Show answer" })).toHaveCount(
      0,
    );
    await page.getByRole("button", { name: /Learned it/ }).click();
    if (n === 4) {
      await expect(page.getByText("3 to learn · Batch of 5")).toBeVisible();
      await start();
    }
  }
  expect(seen.size).toBe(5);
  await expect(page.getByText("Practice", { exact: true })).toBeVisible();
  await expect(page.locator("article")).not.toContainText("Example ");
  await expect(page.locator("article")).not.toContainText("Meaning ");
  await expect(page.getByText(/0 reviewed/)).toBeVisible();
  expect(seen.has(await page.locator("article h1").innerText())).toBeTruthy();
});
