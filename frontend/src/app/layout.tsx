import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import Link from "next/link";
import type { ReactNode } from "react";
import { getMeta } from "@/lib/api";
import { siteUrl } from "@/lib/site";
import { RelativeTime } from "@/components/RelativeTime";
import { Tabs } from "@/components/Tabs";
import "./globals.css";

// Self-hosted (OFL, files in src/fonts), font-display: swap; the body face is preloaded (DESIGN.md section 5).
const sans = localFont({
  src: [
    { path: "../fonts/atkinson-hyperlegible-next-latin-400-normal.woff2", weight: "400", style: "normal" },
    { path: "../fonts/atkinson-hyperlegible-next-latin-700-normal.woff2", weight: "700", style: "normal" },
  ],
  variable: "--font-sans", display: "swap", preload: true,
});
const mono = localFont({
  src: [
    { path: "../fonts/ibm-plex-mono-latin-400-normal.woff2", weight: "400", style: "normal" },
    { path: "../fonts/ibm-plex-mono-latin-600-normal.woff2", weight: "600", style: "normal" },
  ],
  variable: "--font-mono", display: "swap", preload: false,
});

const SITE = siteUrl();

export const metadata: Metadata = {
  // Canonical and share URLs become absolute once SITE_URL exists (D17); until then they stay relative.
  ...(SITE ? { metadataBase: new URL(SITE) } : {}),
  // NOINDEX=1 for temporary deployments: no page may be indexed
  ...(process.env.NOINDEX === "1" ? { robots: { index: false, follow: false } } : {}),
  title: { default: "Dataijob: data and AI jobs, newest first", template: "%s | Dataijob" },
  description: "Data and AI jobs from company career pages worldwide, checked every few hours, newest first.",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#0f2a33" },
    { media: "(prefers-color-scheme: dark)", color: "#0a1418" },
  ],
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  const meta = await getMeta().catch(() => null);
  const now = Date.now();
  return (
    <html lang="en-GB" className={`${sans.variable} ${mono.variable}`}>
      <body>
        <header className="band">
          <div className="wrap">
            <div className="topbar">
              <Link className="wordmark" href="/" aria-label="Dataijob home">datai<span>job</span></Link>
              {meta && (
                <p className="status">
                  <b>{meta.active_jobs.toLocaleString("en")}</b> open roles
                  {meta.last_run_finished_at && <>, updated <RelativeTime iso={meta.last_run_finished_at} serverNow={now} /></>}
                </p>
              )}
            </div>
            <Tabs />
          </div>
        </header>
        <main id="main">{children}</main>
        <footer className="footer">
          <div className="wrap">
            <p>Every job comes straight from a company’s own careers page or a job board that allows reuse, and is
              checked every few hours. Apply on the company’s site.</p>
            <nav aria-label="Footer">
              <Link href="/roles">Jobs by role</Link>
              <Link href="/countries">Jobs by country</Link>
              <Link href="/companies">Companies</Link>
              <Link href="/about">About Dataijob</Link>
            </nav>
          </div>
        </footer>
      </body>
    </html>
  );
}
