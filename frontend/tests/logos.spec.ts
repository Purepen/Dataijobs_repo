// PLAN 11.7 check: logos come from our own host; no page request goes to a third-party host.
import { expect, test } from "@playwright/test";

const API = process.env.API_URL ?? "http://127.0.0.1:8000";

test("a job with a stored logo shows it from our host, and no request leaves the site", async ({ page }) => {
  let job: any;
  let cursor: string | null = null;
  for (let i = 0; i < 40 && !job; i++) {
    const r = await (await fetch(`${API}/jobs?limit=50${cursor ? `&cursor=${cursor}` : ""}`)).json();
    job = r.jobs.find((j: any) => j.logo_id);
    cursor = r.next_cursor;
    if (!cursor) break;
  }
  test.skip(!job, "no company with a stored logo has an active job yet");
  const hosts = new Set<string>();
  page.on("request", (req) => hosts.add(new URL(req.url()).host));
  await page.goto(`/jobs/${job.id}`);
  const img = page.locator(".detail-head .badge-logo img");
  await expect(img).toHaveAttribute("src", `/logos/${job.logo_id}`);
  expect(await img.evaluate((el: HTMLImageElement) => el.complete && el.naturalWidth > 0)).toBeTruthy();
  await page.goto("/");
  expect([...hosts]).toEqual(["localhost:3000"]);
});
