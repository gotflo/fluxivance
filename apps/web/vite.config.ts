import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

/**
 * Typographie française : deux-points, point-virgule, point d'interrogation et guillemets ne passent jamais seuls à la
 * ligne. L'espace insécable est posée à la construction, les sources gardent des espaces ordinaires (dans le code, les
 * deux se valent).
 */
const insecables = {
  name: "espaces-insecables",
  enforce: "pre" as const,
  transform(code: string, id: string) {
    if (!/src.*\.tsx?$/.test(id)) return null;
    return { code: code.replace(/ (?=[:;?!»](?!=))/g, "\u00a0").replace(/« /g, "«\u00a0"), map: null };
  },
};

const local = {
  host: "127.0.0.1",
  port: 5186,
  strictPort: true,
  proxy: { "/api": "http://127.0.0.1:8765" },
};
export default defineConfig({ plugins: [insecables, react()], server: local, preview: local });
