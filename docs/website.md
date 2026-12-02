# Jam Packed landing page (peyton.media/jampacked)

Astro app for Webflow Cloud. Repo: `peytonpocock/jam-packed` (the app lives at the repo root, next to the TouchDesigner visuals).
It runs as its own Webflow Cloud app on the Personal Portfolio site, mounted at `/jampacked`.

## What's in here
- `src/pages/index.astro` the page, including the reactive pixel sunset background (canvas, no libraries)
- `src/pages/api/signup.ts` POST endpoint that stores sign-ups in the app's SQLite (D1) database
- `src/pages/api/signups.csv.ts` private CSV export: `/jampacked/api/signups.csv?key=YOUR_KEY`
- `migrations/0001_signups.sql` creates the `signups` table (Webflow Cloud applies it on deploy)
- `public/` logos, poster, social image, `jampacked.ics` calendar file
- `*-original.png` source images, not committed (see .gitignore)

## Sign-up export key
In the Webflow Cloud dashboard, jam-packed app, environment for `main`, add a **secret**
environment variable `SIGNUPS_KEY` set to any long random string. The CSV link only works
with that key; without it the export returns 404.

## Updating
Edit files here, commit to `main`, push. Webflow Cloud redeploys automatically.
