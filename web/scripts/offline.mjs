// Embed the checked Vite build and its own data in one file for an offline demo.
import { mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import assert from "node:assert/strict";

const dist = new URL("../dist/", import.meta.url);
const target = new URL("../../deliverables/", import.meta.url);
const read = (path) => readFileSync(new URL(path, dist), "utf8");
const snapshots = readdirSync(new URL("data/", dist)).filter((file) => file.endsWith(".json"));
const embedded = snapshots.map((file) => {
  const data = JSON.stringify(JSON.parse(read("data/" + file))).replaceAll("<", "\\u003c");
  return `<script type="application/json" id="data-${file.slice(0, -5)}">${data}</script>`;
}).join("\n");
const html = read("index.html")
  .replace(/<script type="module"[^>]*src="([^"]+)"><\/script>/,
    (_, path) => `${embedded}\n<script type="module">${read(path).replace(/<\/script/gi, "<\\/script")}</script>`)
  .replace(/<link rel="stylesheet"[^>]*href="([^"]+)"[^>]*>/,
    (_, path) => `<style>${read(path)}</style>`);
assert.ok(html.includes('id="data-meta"') && html.includes("<style>"));
assert.doesNotMatch(html, /<(?:script|link) [^>]*(?:src|href)="\.\/assets\//);
mkdirSync(target, { recursive: true });
writeFileSync(new URL("dashboard.html", target), html);
console.log("Offline dashboard written to deliverables/dashboard.html");
