import { expect, test } from "@playwright/test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { VideoSources } from "./src/app/video-sources";

test("video sources retain distinct timestamps and ignore unrelated sources", async ({
  page,
}) => {
  const first = "https://www.youtube.com/watch?v=CWOV_hZjJjY&t=103s";
  const second = "https://www.youtube.com/watch?v=abcdefghijk&t=3723s";
  const sources = [
    first,
    first,
    second,
    "Book",
    first.replace(".com", ".com.example.org"),
  ];
  await page.setContent(
    renderToStaticMarkup(createElement(VideoSources, { sources })),
  );
  const links = page.getByRole("link");
  await expect(links).toHaveText([/01:43/, /1:02:03/]);
  await expect(links.first()).toHaveAttribute("href", first);
  await expect(links.last()).toHaveAttribute("href", second);
  await expect(links.first()).toHaveAttribute("target", "_blank");
  expect(
    renderToStaticMarkup(createElement(VideoSources, { sources: ["Book"] })),
  ).toBe("");
});
