import type { APIRoute } from "astro";
import type { D1Database } from "@cloudflare/workers-types";

export const config = { runtime: "edge" };
export const prerender = false;

// Private export of everyone who signed up.
// Usage: /jampacked/api/signups.csv?key=<SIGNUPS_KEY>
// SIGNUPS_KEY is a secret environment variable set in the Webflow Cloud dashboard.
export const GET: APIRoute = async ({ url, locals }) => {
  const env = (locals as any).runtime?.env ?? {};
  const expected = env.SIGNUPS_KEY as string | undefined;
  const given = url.searchParams.get("key") || "";
  if (!expected || given.length !== expected.length || given !== expected) {
    return new Response("Not found", { status: 404 });
  }

  const db = env.DB as D1Database;
  const { results } = await db
    .prepare("SELECT email, name, created_at FROM signups ORDER BY created_at ASC")
    .all<{ email: string; name: string | null; created_at: string }>();

  const esc = (v: unknown) => {
    const s = v == null ? "" : String(v);
    // Quote everything and neutralise spreadsheet formulas.
    const safe = /^[=+\-@]/.test(s) ? "'" + s : s;
    return '"' + safe.replace(/"/g, '""') + '"';
  };
  const rows = [["email", "name", "signed_up_utc"], ...results.map((r) => [r.email, r.name, r.created_at])];
  const csv = rows.map((r) => r.map(esc).join(",")).join("\r\n") + "\r\n";

  return new Response(csv, {
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": 'attachment; filename="jampacked-signups.csv"',
      "Cache-Control": "no-store",
    },
  });
};
