// PLAN 10.5 check: each filter, applied through the page's own form, changes the URL, and the page's result count
// equals the API's total for the same parameters. Plus: no horizontal scroll at 390 px.
import { expect, test, type Page } from "@playwright/test";

const API = process.env.API_URL ?? "http://127.0.0.1:8000";

async function apiTotal(params: Record<string, string>): Promise<number> {
  const res = await fetch(`${API}/jobs?${new URLSearchParams({ ...params, limit: "1" })}`);
  expect(res.ok).toBeTruthy();
  return (await res.json()).total;
}

async function shownTotal(page: Page): Promise<number> {
  const text = await page.locator(".listhead p").innerText();       // "1,234 jobs, 1 filter on"
  return Number(text.match(/^([\d,]+) jobs?/)![1].replace(/,/g, ""));
}

async function openMore(page: Page) {
  const more = page.locator("details.more");
  if (!(await more.getAttribute("open"))) await more.locator("summary").click();
}

const CASES: { name: string; url: RegExp; api: (page: Page) => Promise<Record<string, string>>;
               apply: (page: Page) => Promise<void> }[] = [
  { name: "search", url: /[?&]q=python/, api: async () => ({ q: "python" }),
    apply: async (p) => { await p.getByRole("searchbox", { name: "Search jobs" }).fill("python");
                          await p.getByRole("button", { name: "Find jobs" }).click(); } },
  { name: "role", url: /[?&]role=data-engineer/, api: async () => ({ role: "data_engineer" }),
    apply: async (p) => { await p.getByLabel("Role").selectOption("data-engineer");
                          await p.getByRole("button", { name: "Find jobs" }).click(); } },
  { name: "country", url: /[?&]country=us/, api: async () => ({ country: "US" }),
    apply: async (p) => { await p.getByLabel("Country").selectOption("us");
                          await p.getByRole("button", { name: "Find jobs" }).click(); } },
  { name: "seniority", url: /[?&]seniority=senior/, api: async () => ({ seniority: "senior" }),
    apply: async (p) => { await openMore(p); await p.getByLabel("Seniority").selectOption("senior");
                          await p.getByRole("button", { name: "Apply filters" }).click(); } },
  { name: "region", url: /[?&]region=uk-europe/, api: async () => ({ region: "uk_eu" }),
    apply: async (p) => { await openMore(p); await p.getByLabel("Region").selectOption("uk-europe");
                          await p.getByRole("button", { name: "Apply filters" }).click(); } },
  { name: "remote", url: /[?&]remote=remote/, api: async () => ({ remote: "remote" }),
    apply: async (p) => { await openMore(p); await p.getByLabel("Work mode").selectOption("remote");
                          await p.getByRole("button", { name: "Apply filters" }).click(); } },
  { name: "salary known", url: /[?&]pay=1/, api: async () => ({ has_salary: "true" }),
    apply: async (p) => { await openMore(p); await p.getByLabel("Only jobs that state pay").check();
                          await p.getByRole("button", { name: "Apply filters" }).click(); } },
];

for (const c of CASES) {
  test(`filter: ${c.name} changes the URL and matches the API count`, async ({ page }) => {
    await page.goto("/");
    const all = await shownTotal(page);
    await c.apply(page);
    await expect(page).toHaveURL(c.url);
    const shown = await shownTotal(page);
    expect(shown).toBe(await apiTotal(await c.api(page)));
    expect(shown).toBeLessThan(all);                               // the filter narrowed the list
    expect(shown).toBeGreaterThan(0);
  });
}

test("filters combine and the empty state names each filter to remove", async ({ page }) => {
  await page.goto("/?role=research-scientist&region=africa&pay=1");
  await expect(page.getByRole("heading", { name: /No jobs match all of these filters/ })).toBeVisible();
  for (const label of ["Research Scientist", "Africa", "States pay"]) {
    await expect(page.getByRole("link", { name: `Remove filter ${label}` })).toBeVisible();
  }
  await page.getByRole("link", { name: "Remove filter Africa" }).click();
  await expect(page).not.toHaveURL(/region=/);
  await expect(page).toHaveURL(/role=research-scientist/);
});

test("pagination moves to the next 20 jobs without repeats", async ({ page }) => {
  await page.goto("/");
  const first = await page.locator(".card-link").allInnerTexts();
  const firstHrefs = await page.locator(".card-link").evaluateAll((a) => a.map((x) => x.getAttribute("href")));
  await page.getByRole("link", { name: "Next jobs" }).click();
  await expect(page).toHaveURL(/cursor=/);
  const secondHrefs = await page.locator(".card-link").evaluateAll((a) => a.map((x) => x.getAttribute("href")));
  expect(first).toHaveLength(20);
  expect(secondHrefs.filter((h) => firstHrefs.includes(h))).toEqual([]);
  await expect(page.locator(".pager p")).toContainText("21–40");
});

test.describe("phone, 390 px wide", () => {
  test.use({ viewport: { width: 390, height: 844 } });
  for (const path of ["/", "/today", "/this-week", "/remote", "/roles", "/regions", "/countries", "/companies",
                      "/?role=data-engineer&region=uk-europe&remote=hybrid&pay=1", "/about", "/does-not-exist"]) {
    test(`no horizontal scroll on ${path}`, async ({ page }) => {
      await page.goto(path);
      const [scroll, client] = await page.evaluate(() =>
        [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
      expect(scroll).toBeLessThanOrEqual(client);
    });
  }
});
