// Social share image (unvibe finish checklist): the band colour, the wordmark, one plain sentence. Flat, no gradient.
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { ImageResponse } from "next/og";

export const alt = "Dataijob: data and AI jobs from company career pages, newest first";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default async function OpengraphImage() {
  const dir = join(process.cwd(), "src", "fonts");
  const [mono, sansBold, sans] = await Promise.all([
    readFile(join(dir, "ibm-plex-mono-latin-600-normal.woff")),
    readFile(join(dir, "atkinson-hyperlegible-next-latin-700-normal.woff")),
    readFile(join(dir, "atkinson-hyperlegible-next-latin-400-normal.woff")),
  ]);
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between",
                    background: "#0f2a33", color: "#e6f2f3", padding: "72px 80px", fontFamily: "Atkinson" }}>
        <div style={{ display: "flex", fontFamily: "Plex Mono", fontSize: 56, letterSpacing: -2 }}>
          datai<span style={{ color: "#5cc3c9", textDecoration: "underline" }}>job</span>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
          <div style={{ fontSize: 76, fontWeight: 700, lineHeight: 1.05, letterSpacing: -1 }}>Data and AI jobs, newest first</div>
          <div style={{ fontSize: 34, color: "#b9d3d6" }}>Straight from company career pages worldwide, checked every few hours.</div>
        </div>
        <div style={{ display: "flex", gap: 16 }}>
          {["#8cc0f5", "#5cc3c9", "#7fcf95", "#a9b0f2", "#e2a6df"].map((c) => (
            <div key={c} style={{ width: 120, height: 14, borderRadius: 7, background: c }} />
          ))}
        </div>
      </div>
    ),
    { ...size, fonts: [
      { name: "Plex Mono", data: mono, weight: 600, style: "normal" },
      { name: "Atkinson", data: sansBold, weight: 700, style: "normal" },
      { name: "Atkinson", data: sans, weight: 400, style: "normal" },
    ] },
  );
}
