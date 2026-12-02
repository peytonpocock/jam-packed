# Jam Packed visuals

Interactive visuals for events: TouchDesigner as the live engine, with everything
that matters (shaders, presets, logic) kept as plain text files in this repo.

- `docs/tech-plan.md` the overall plan
- `playground/GUIDE.md` start here: Kinect setup and the reactive shader playground
- `shaders/` GLSL looks, each linked live into TouchDesigner
- `presets/looks.json` named looks (keys 1 to 9 in the playground)
- `library/catalog.yaml` the tagged video library, filled by `library/tools/scan.py`
- `Videos/` (not in git) originals plus contact-sheet thumbnails

## Website (peyton.media/jampacked)

The event landing page is an Astro app at the root of this repo (`src/`, `public/`,
`migrations/`, `package.json`), deployed by Webflow Cloud from `main` at mount path
`/jampacked`. See `docs/website.md` for sign-ups, the CSV export key and updating.
