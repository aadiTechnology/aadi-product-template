import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";

const at = (p: string) => fileURLToPath(new URL(p, import.meta.url));

// Development: run the API (uvicorn app.main:factory --factory --port 8400) and `npm run dev`. The Aadi UI kit is vendored (pinned, checksummed) in src/aadi-ui:
// update it with `node <aadi-ui-libraries>/tools/vendor.mjs install web src/aadi-ui`, never by hand.
export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@aadi/design-tokens": at("./src/aadi-ui/design-tokens/index.ts"), "@aadi/theme-engine": at("./src/aadi-ui/theme-engine/index.ts"), "@aadi/web-ui": at("./src/aadi-ui/web-ui/index.ts") } },
  server: { port: 5176, proxy: { "/api": "http://127.0.0.1:8400", "/auth": "http://127.0.0.1:8400" } },
});
