// PLAN 11.2 check (local part): JobPosting JSON-LD on 3 full jobs meets the required-property rules from Google's
// JobPosting docs (read 2026-12-18); snippet jobs carry no JobPosting markup (D11). Google's Rich Results Test itself
// needs a public URL and runs once a domain exists.
import { expect, test } from "@playwright/test";

const API = process.env.API_URL ?? "http://127.0.0.1:8000";
const UNITS = ["HOUR", "DAY", "WEEK", "MONTH", "YEAR"];

async function scan(want: (d: any) => boolean, n: number): Promise<any[]> {
  const out: any[] = [];
  let cursor: string | null = null;
  for (let i = 0; i < 40 && out.length < n; i++) {
    const r = await (await fetch(`${API}/jobs?limit=50${cursor ? `&cursor=${cursor}` : ""}`)).json();
    for (const j of r.jobs) {
      if (out.length >= n) break;
      const d = await (await fetch(`${API}/jobs/${j.id}`)).json();
      if (want(d)) out.push(d);
    }
    cursor = r.next_cursor;
    if (!cursor) break;
  }
  return out;
}

async function ldOf(page: any): Promise<any[]> {
  const blocks = await page.locator('script[type="application/ld+json"]').allTextContents();
  return blocks.map((b: string) => JSON.parse(b)).filter((d: any) => d["@type"] === "JobPosting");
}

test("3 full jobs carry valid JobPosting markup", async ({ page }) => {
  const eligible = (d: any) => d.content_policy === "full" && d.status === "active" && d.posted_at && d.countries.length;
  const jobs = [...await scan((d) => eligible(d) && d.remote_type === "remote", 1),
                ...await scan((d) => eligible(d) && d.salary, 1),
                ...await scan((d) => eligible(d) && d.remote_type !== "remote", 1)];
  expect(jobs.length).toBe(3);
  for (const job of jobs) {
    await page.goto(`/jobs/${job.id}`);
    const [ld, ...more] = await ldOf(page);
    expect(more).toHaveLength(0);
    expect(ld["@context"]).toBe("https://schema.org/");
    expect(ld.title).toBe(job.title);
    expect(ld.description).toBe(job.description);
    expect(ld.description).not.toBe(ld.title);
    expect(ld.datePosted).toBe(job.posted_at);                                    // the employer's date, never first_seen
    expect(ld.hiringOrganization).toEqual({ "@type": "Organization", name: job.company });
    if (job.remote_type === "remote") {
      expect(ld.jobLocationType).toBe("TELECOMMUTE");
      expect(ld.applicantLocationRequirements.length).toBeGreaterThan(0);
    } else {
      expect(ld.jobLocationType).toBeUndefined();                                // hybrid is not 100 % remote
      const places = [].concat(ld.jobLocation);
      expect(places.length).toBeGreaterThan(0);
      for (const p of places as any[]) expect(p.address.addressCountry).toMatch(/^[A-Z]{2}$/);
    }
    expect(ld.validThrough).toBeUndefined();                                     // expiry unknown -> omitted
    if (ld.baseSalary) {
      expect(ld.baseSalary.currency).toMatch(/^[A-Z]{3}$/);
      expect(UNITS).toContain(ld.baseSalary.value.unitText);
      await expect(page.locator(".applybox dd.num")).toBeVisible();              // salary in markup is visible too
    }
  }
});

test("snippet jobs carry no JobPosting markup", async ({ page }) => {
  const [job] = await scan((d) => d.content_policy === "snippet", 1);
  await page.goto(`/jobs/${job.id}`);
  expect(await ldOf(page)).toHaveLength(0);
});
