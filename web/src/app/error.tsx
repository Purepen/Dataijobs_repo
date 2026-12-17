"use client";
// Shown when the API cannot answer (down, slow, restarting). Keeps the header and offers a retry.
import { useEffect } from "react";

export default function Error({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => { console.error(error); }, [error]);
  return (
    <div className="wrap">
      <section className="pagehead" style={{ paddingBottom: "var(--s-9)" }}>
        <h1>The job list did not load</h1>
        <p className="lede">Our job database did not answer in time. This is usually brief; trying again normally works.</p>
        <div className="more-actions" style={{ marginTop: "var(--s-5)" }}>
          <button className="btn" type="button" onClick={() => reset()}>Try again</button>
          <a className="textlink" href="/">Go to the latest jobs</a>
        </div>
      </section>
    </div>
  );
}
