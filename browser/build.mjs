import {readdir, readFile, writeFile} from "node:fs/promises";
import {dirname, join} from "node:path";
import {fileURLToPath} from "node:url";

const browser = dirname(fileURLToPath(import.meta.url));
const src = join(browser, "../src");
const sources = {"engine.py": await readFile(join(browser, "engine.py"), "utf8")};
for (const entry of await readdir(join(src, "rig_state_fsm"), {recursive: true, withFileTypes: true})) {
  if (entry.isFile() && entry.name.endsWith(".py")) {
    const path = join(entry.parentPath, entry.name);
    sources[path.slice(src.length + 1).replaceAll("\\", "/")] = await readFile(path, "utf8");
  }
}
const worker = "const sources = " + JSON.stringify(sources) + ";\n" +
  await readFile(join(browser, "worker.js"), "utf8");
const template = await readFile(join(src, "rig_state_fsm/workbench.html"), "utf8");
const transport = await readFile(join(browser, "transport.js"), "utf8");
const bootstrap = transport.replace("/* WORKER_SOURCE */", () => JSON.stringify(worker).replaceAll("<", "\\u003c"));
const output = process.argv[2] ?? join(browser, "standalone.html");
await writeFile(output, template.replace("<script>", () => "<script>\n" + bootstrap + "\n</script>\n<script>")
  .replace("Classify drilling operations from surface EDR data.", "Classify drilling operations in your browser. The runtime downloads on first use."));
console.log(output);
