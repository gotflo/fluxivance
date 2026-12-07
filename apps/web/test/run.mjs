// Lance tous les tests TypeScript sans dépendre de l'expansion des jokers par le shell (cmd.exe ne la fait pas).
import { spawnSync } from "node:child_process";
import { readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const folder = dirname(fileURLToPath(import.meta.url));
const files = readdirSync(folder).filter((name) => name.endsWith(".test.ts")).sort().map((name) => join(folder, name));
if (files.length === 0) {
  console.error("Aucun fichier *.test.ts.");
  process.exit(1);
}
const result = spawnSync(process.execPath, ["--import", "tsx", "--test", ...files], { stdio: "inherit" });
process.exit(result.status ?? 1);
