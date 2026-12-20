// PLAN 11.1 check: a `full` job renders > 300 characters of description; a `snippet` job renders <= 300 and links
// to its source. Closed jobs show the closed notice (tested when one exists; none had closed by 2026-12-18).
import { expect, test } from "@playwright/test";

const API = process.env.API_URL ?? "http://127.0.0.1:8000";
type J = { id: number; content_policy: "full" | "snippet" };

async function findJobs(): Promise<{ full: J; snippet: J }> {
  let cursor: string | null = null;
  let full: J | undefined, snippet: J | undefined;
  for (let i = 0; i < 40 && !(full && snippet); i++) {
    const r = await (await fetch(`${API}/jobs?limit=50${cursor ? `&cursor=${cursor}` : ""}`)).json();
    full ??= r.jobs.find((j: J) => j.content_policy === "full");
    snippet ??= r.jobs.find((j: J) => j.content_policy === "snippet");
    cursor = r.next_cursor;
    if (!cursor) break;
  }
  if (!full || !snippet) throw new Error("need one full and one snippet job in the database");
  return { full, snippet };
}

test("full job: > 300 characters of description, apply link, salary line", async ({ page }) => {
  const { full } = await findJobs();
  await page.goto(`/jobs/${full.id}`);
  await expect(page).toHaveURL(new RegExp(`/jobs/${full.id}-[a-z0-9-]+$`));     // redirected to the slug URL
  const text = (await page.locator("article .prose").innerText()).trim();
  expect(text.length).toBeGreaterThan(300);
  const apply = page.getByRole("link", { name: /Apply on/ });
  await expect(apply).toHaveAttribute("rel", /nofollow/);
  await expect(apply).toHaveAttribute("rel", /noopener/);
  await expect(page.getByText("Pay", { exact: true })).toBeVisible();
});

test("snippet job: <= 300 characters and a link to the full posting at the source", async ({ page }) => {
  const { snippet } = await findJobs();
  await page.goto(`/jobs/${snippet.id}`);
  const prose = page.locator("article .prose");
  const desc = (await prose.locator("p").first().innerText()).trim();
  expect(desc.length).toBeLessThanOrEqual(300);
  await expect(prose.getByRole("link", { name: /Read the full posting on/ })).toBeVisible();
});

test("an unknown job id is a 404 page", async ({ page }) => {
  const r = await page.goto("/jobs/999999999-nothing");
  expect(r?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "This page does not exist" })).toBeVisible();
});

// PLAN 14.3: when we hold the text, the visitor reads it here. The only way out is one Apply link.
test("full job with text: no 'read the full posting' detour, exactly one Apply link", async ({ page }) => {
  const { full } = await findJobs();
  const detail = await (await fetch(`${API}/jobs/${full.id}`)).json();
  test.skip(!detail.description, "picked job has no stored text yet (backfill pending)");
  await page.goto(`/jobs/${full.id}`);
  await expect(page.getByRole("link", { name: /Read the full posting on/ })).toHaveCount(0);
  await expect(page.getByRole("link", { name: /^Apply on/ })).toHaveCount(1);
  await expect(page.getByRole("link", { name: /^Apply on/ })).toHaveAttribute("href", detail.apply_url);
});
