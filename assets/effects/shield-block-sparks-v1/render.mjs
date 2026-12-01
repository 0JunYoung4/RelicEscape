// Reproduce with the project-local pixelfx checkout; no network or package install.
import { copyFileSync, existsSync, mkdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

const output = dirname(fileURLToPath(import.meta.url));
const root = resolve(output, "../../..");
const checkout = resolve(process.argv[2] ?? join(root, ".cache/pixelfx"));
if (!existsSync(join(checkout, "tools/render.mjs"))) {
  throw new Error(`pixelfx checkout not found: ${checkout}`);
}
const id = "impacts/relic-shield-block";
const source = join(checkout, "src/fx/impacts/relic-shield-block.js");
mkdirSync(dirname(source), { recursive: true });
copyFileSync(join(output, "shield-block-sparks.js"), source);
for (const args of [["tools/check.mjs", id],
                    ["tools/render.mjs", id, "--sheet", "--all", "--zoom", "4", "--no-actor"]]) {
  const result = spawnSync(process.execPath, args, { cwd: checkout, stdio: "inherit" });
  if (result.status !== 0) process.exit(result.status ?? 1);
}
const record = join(checkout, "records", id);
for (const [from, to] of [["relic-shield-block.png", "shield-block-sparks.png"],
                          ["relic-shield-block.json", "shield-block-sparks.json"],
                          ["contact.png", "contact.png"]]) {
  copyFileSync(join(record, from), join(output, to));
}
// The exported image name follows the catalog id; retain frames and fix the local basename.
const { readFileSync, writeFileSync } = await import("node:fs");
const metadata = JSON.parse(readFileSync(join(output, "shield-block-sparks.json"), "utf8"));
metadata.meta.image = "shield-block-sparks.png";
writeFileSync(join(output, "shield-block-sparks.json"), JSON.stringify(metadata, null, 2) + "\n");
for (const [from, to] of [["LICENSE", "LICENSE.pixelfx.txt"], ["NOTICE.md", "NOTICE.pixelfx.md"]]) {
  copyFileSync(join(checkout, from), join(output, to));
}
console.log(`Saved shield contact assets to ${output}`);
