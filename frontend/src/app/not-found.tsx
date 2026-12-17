import Link from "next/link";
import { Icon } from "@/components/Icon";

export default function NotFound() {
  return (
    <div className="wrap">
      <section className="pagehead" style={{ paddingBottom: "var(--s-9)" }}>
        <h1>This page does not exist</h1>
        <p className="lede">The link may be mistyped, or the page has moved. Jobs that have closed keep their page, so
          this is not a closed job.</p>
        <form className="finder finder-compact" method="get" action="/" role="search">
          <label className="field"><Icon name="search" /><span className="visually-hidden">Search jobs</span>
            <input type="search" name="q" placeholder="Title, skill or company" /></label>
          <button className="btn" type="submit">Find jobs</button>
        </form>
        <p style={{ marginTop: "var(--s-5)" }}><Link className="textlink" href="/">See the latest jobs</Link></p>
      </section>
    </div>
  );
}
