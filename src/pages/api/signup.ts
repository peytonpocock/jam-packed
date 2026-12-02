import type { APIRoute } from "astro";
import type { D1Database } from "@cloudflare/workers-types";

export const config = { runtime: "edge" };
export const prerender = false;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
  });

const EMAIL = /^[^\s@]{1,64}@[^\s@]{1,190}\.[^\s@]{2,24}$/;

export const POST: APIRoute = async ({ request, locals }) => {
  let data: Record<string, unknown> = {};
  try {
    const type = request.headers.get("content-type") || "";
    if (type.includes("application/json")) data = await request.json();
    else data = Object.fromEntries((await request.formData()).entries());
  } catch {
    return json({ ok: false, error: "Couldn't read that, try again." }, 400);
  }

  // Honeypot: real people never fill this field in.
  if (typeof data.website === "string" && data.website.trim() !== "") return json({ ok: true });

  const email = String(data.email ?? "").trim().toLowerCase();
  const name = String(data.name ?? "").trim().slice(0, 80) || null;
  if (!EMAIL.test(email)) return json({ ok: false, error: "That email doesn't look right." }, 400);

  const db = (locals as any).runtime?.env?.DB as D1Database | undefined;
  if (!db) return json({ ok: false, error: "Sign-ups are offline right now, try again soon." }, 503);

  try {
    await db
      .prepare("INSERT INTO signups (email, name) VALUES (?1, ?2) ON CONFLICT(email) DO NOTHING")
      .bind(email, name)
      .run();
  } catch (err) {
    console.error("signup insert failed", err);
    return json({ ok: false, error: "Something went wrong, try again." }, 500);
  }
  return json({ ok: true });
};
