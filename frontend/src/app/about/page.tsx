import type { Metadata } from "next";

export const metadata: Metadata = { title: "About Dataijob",
  description: "Where Dataijob's jobs come from, how often they are checked, and how closed jobs are removed." };

export default function About() {
  return (
    <div className="wrap">
      <section className="pagehead"><h1>About Dataijob</h1></section>
      <div className="prose" style={{ marginTop: 0, paddingBottom: "var(--s-8)" }}>
        <p>Dataijob lists data and AI jobs: analysts, data engineers, data scientists, ML and AI engineers, researchers,
          product managers and leaders in those teams.</p>
        <h2>Where the jobs come from</h2>
        <p>Most jobs are read directly from companies’ own career pages (Greenhouse, Ashby, Lever, Workable,
          SmartRecruiters, Recruitee, Personio and Teamtailor boards). A few come from job boards whose terms allow it;
          those show where they came from and link back.</p>
        <h2>How fresh they are</h2>
        <p>Every source is checked every few hours. A job that disappears from its company’s page twice in a row is
          marked closed. Jobs are sorted by the date the company posted them; when a company gives no date, by the
          date we first saw the job.</p>
        <h2>Pay</h2>
        <p>Salary is shown only when the company publishes it as data. We never guess it from the text.</p>
        <h2>Our crawler</h2>
        <p>Dataijob reads public job feeds politely, one request at a time per site, and stops when asked.</p>
      </div>
    </div>
  );
}
