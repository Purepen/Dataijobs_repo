// PLAN 11.7: company logos are served from our own host (never hot-linked, so visitors are not tracked by third
// parties). The API holds the re-encoded PNG; this route passes it through with a long cache.
const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

export async function GET(_req: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^\d{1,12}$/.test(id)) return new Response("Not found\n", { status: 404 });
  const r = await fetch(`${API_URL}/logos/${id}`, { next: { revalidate: 86_400 } });
  if (!r.ok) return new Response("Not found\n", { status: 404 });
  return new Response(await r.arrayBuffer(), {
    headers: { "content-type": "image/png", "cache-control": "public, max-age=86400", "x-content-type-options": "nosniff" },
  });
}
