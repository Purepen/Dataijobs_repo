// 10.1 scaffold only: proves a server component reads the API. Design arrives in 10.3–10.4 after DESIGN.md is approved.
import { getMeta, listJobs } from "@/lib/api";

export const revalidate = 300; // seconds; must be a literal (Next.js segment config). Same value as REVALIDATE_SECONDS.

export default async function Home() {
  const [meta, page] = await Promise.all([getMeta(), listJobs({ limit: "20" })]);
  return (
    <main>
      <h1>Data and AI jobs</h1>
      <p>{meta.active_jobs} open roles</p>
      <ul>
        {page.jobs.map((j) => (
          <li key={j.id}>
            {j.title}, {j.company}
          </li>
        ))}
      </ul>
    </main>
  );
}
