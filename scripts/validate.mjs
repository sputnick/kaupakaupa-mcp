import { createHash } from "node:crypto";
import assert from "node:assert/strict";
import { lstatSync, readFileSync } from "node:fs";
import Ajv2020 from "ajv/dist/2020.js";
import { parse } from "yaml";

const root = new URL("../", import.meta.url);
const read = (path) => readFileSync(new URL(path, root));
const json = (path) => JSON.parse(read(path));
const ajv = new Ajv2020({ allErrors: true });

for (const [file, schema] of [
  ["plugin.json", "schemas/plugin.schema.json"],
  ["mcp.json", "schemas/mcp.schema.json"],
]) {
  const validate = ajv.compile(json(schema));
  assert(validate(json(file)), `${file}: ${ajv.errorsText(validate.errors)}`);
}

const plugin = json("plugin.json");
const claude = json(".claude-plugin/plugin.json");
const mcp = json("mcp.json").mcpServers;
const claudeMcp = json(".mcp.json").mcpServers;
const marketplace = json(".agents/plugins/marketplace.json");
const entry = marketplace.plugins[0];
assert.match(plugin.version, /^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$/);
assert.equal(plugin.name, "kaupakaupa");
assert.equal(claude.name, plugin.name);
assert.equal(claude.version, plugin.version);
assert.deepEqual(claude.author, plugin.author);
assert.equal(marketplace.plugins.length, 1);
assert.equal(entry.name, plugin.name);
assert.deepEqual(entry.source, { source: "local", path: "./" });
assert.deepEqual(entry.policy, { installation: "AVAILABLE", authentication: "ON_INSTALL" });
assert.equal(json(".claude-plugin/marketplace.json").plugins[0].source, "./");
assert.deepEqual(Object.keys(mcp), [plugin.name]);
assert.deepEqual(Object.keys(claudeMcp), [plugin.name]);
assert.deepEqual(mcp[plugin.name], { type: "streamable-http", url: "https://mcp.kaupakaupa.is/mcp" });
assert.deepEqual(claudeMcp[plugin.name], { type: "http", url: mcp[plugin.name].url });

const openai = plugin.extensions["com.openai"];
const presentation = openai.interface;
assert.equal(presentation.category, "Other");
assert(presentation.capabilities.length > 0 && presentation.capabilities.length <= 20);
assert(presentation.capabilities.every(value => typeof value === "string" && value.trim() && value.length <= 120));
for (const [kind, count] of [["positive", 5], ["negative", 3]]) {
  const cases = openai.review.test_cases[kind];
  assert.equal(cases.length, count, `${kind} review case count`);
  for (const entry of cases) {
    for (const field of ["description", "prompt", "expected_behavior", ...(kind === "positive" ? ["tools_triggered"] : [])]) {
      assert.equal(typeof entry[field], "string");
      assert(entry[field].trim().length > 0 && entry[field].length <= 4000, field);
    }
  }
}
for (const [field, max] of [
  ["displayName", 30], ["shortDescription", 30], ["longDescription", 4000], ["developerName", 80],
]) {
  assert(presentation[field].length > 0 && presentation[field].length <= max, `Invalid ${field}`);
}
assert(!Object.hasOwn(openai, "hooks") && !Object.hasOwn(claude, "hooks"));
assert(presentation.defaultPrompt.length <= 3);
assert(presentation.defaultPrompt.every((prompt) => prompt.length > 0 && prompt.length <= 128));
assert.equal(new Set(presentation.defaultPrompt).size, presentation.defaultPrompt.length);
for (const field of ["websiteURL", "supportURL", "privacyPolicyURL"]) {
  const url = new URL(presentation[field]);
  assert.equal(url.origin, "https://kaupakaupa.is");
  assert(!url.username && !url.password);
}
assert.match(presentation.logo, /^\.\/[a-z0-9._/-]+\.png$/);
assert(!presentation.logo.split("/").includes(".."));
assert.equal(presentation.composerIcon, presentation.logo);
const icon = read(presentation.logo);
assert(icon.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10])));
assert.equal(icon.toString("ascii", 12, 16), "IHDR");
assert.equal(icon.readUInt32BE(16), 1024);
assert.equal(icon.readUInt32BE(20), 1024);
assert(icon.length <= 1024 * 1024, "Icon must be at most 1 MiB");

const skillPath = "skills/kaupakaupa-shopping/SKILL.md";
const skill = read(skillPath).toString("utf8");
const frontmatter = skill.match(/^---\r?\n([\s\S]+?)\r?\n---\r?\n/);
assert(frontmatter, "The shopping skill needs YAML frontmatter");
const attributes = parse(frontmatter[1]);
assert.deepEqual(Object.keys(attributes).sort(), ["description", "name"]);
assert.equal(attributes.name, "kaupakaupa-shopping");
assert.equal(typeof attributes.description, "string");
assert(attributes.description.trim().length > 0 && attributes.description.length <= 1024);
assert(skill.includes(mcp[plugin.name].url));
assert(lstatSync(new URL("references/recipes.md", new URL(skillPath, root))).isFile());

const taxonomy = "skills/kaupakaupa-shopping/references/taxonomy/";
const index = json(taxonomy + "index.json");
assert(index.locales.includes("is") && index.locales.includes("en"));
assert.deepEqual(Object.keys(index.sha256).sort(), ["LICENSE", "tree.tsv", ...index.locales.map(l => l + ".tsv")].sort());
for (const locale of index.locales) assert.match(locale, /^[a-z]{2}(-[A-Z]{2})?$/);
for (const [name, digest] of Object.entries(index.sha256)) {
  assert.equal(createHash("sha256").update(read(taxonomy + name)).digest("hex"), digest, name);
}
console.log("Portable schemas, manifests, marketplace, assets and shopping skill validated.");
