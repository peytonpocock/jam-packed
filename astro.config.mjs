// @ts-check
import { defineConfig } from "astro/config";
import cloudflare from "@astrojs/cloudflare";

// Webflow Cloud sets `base` and `build.assetsPrefix` at build time (mount path /jampacked),
// so they are deliberately left out here.
export default defineConfig({
  output: "server",
  adapter: cloudflare({ platformProxy: { enabled: true } }),
});
