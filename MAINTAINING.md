# Maintaining this repository

This repository documents a server that lives elsewhere. The server at `https://mcp.kaupakaupa.is/mcp` is the source of truth: its own instructions and tool descriptions are what every client receives. The files here must describe what the live server does, and nothing it does not yet do.

## When the server changes

Update this repository in the same piece of work as any change to the server's tools, their inputs or outputs, its instructions, its limits or its address. Do not publish a description of a tool before that tool is live.

| Server change | Update here |
|---|---|
| A tool is added, removed or renamed | The tools table in `README.md`; the "Which tool when" table and any recipe in the skill; `CHANGELOG.md` |
| A tool's input or output field changes | Every example call in `skills/kaupakaupa-shopping/SKILL.md` and `references/recipes.md` that uses it |
| The server's instructions gain or lose a warning | Sections 2 and 5 of the skill, and "Known limits of the data" in `README.md` |
| A data problem is fixed in the backend (matching, categories, brands, pictures) | Remove or soften the matching workaround in the skill and in `README.md`; a stale workaround wastes calls |
| Limits change (calls per minute or day, page depth, batch size) | "Limits and privacy" in `README.md`; section 8 of the skill |
| Protocol versions or transport change | The top of `docs/clients.md` and its troubleshooting section |
| The server's address changes | `.mcp.json`, `README.md`, section 1 of the skill, and every snippet in `docs/clients.md` |
| A new market is served | `README.md` (market and currency lines) and the recipe examples |
| The server's name, short description, website, icon or address changes | `server.json`, the MCP Registry entry. A published version cannot be changed: raise `version` and publish it again |

## Check before you commit

1. Connect to the live server and list its tools. Every tool name in `README.md`, the skill and the recipes must be in that list, and every tool in that list must be in the README table.

   ```bash
   npx @modelcontextprotocol/inspector --server-url https://mcp.kaupakaupa.is/mcp --transport http
   ```

2. Run each example call in the skill and recipes that you touched, and read the answer.
3. Run `claude plugin validate .` in this folder. The repository is also a Claude Code plugin (`.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.mcp.json`), and the skill keeps to the frontmatter fields other agents accept (`name`, `description`).
4. Add a dated line to `CHANGELOG.md`.

## Validate and build a package

Maintainers need Node 22 or later and Python 3.11 or later. Install the locked dependencies with `npm ci --ignore-scripts`. The portable schemas under `schemas/` are snapshots of the published Agent Plugins 1.0.0 schemas.

| Command | Check |
|---|---|
| `npm run validate` | Offline JSON Schemas, manifests, endpoint consistency, skill frontmatter, and icon |
| `npm run test:checks` | Offline regression tests for the live search assertions |
| `npm run test:package` | Extract both ZIPs, verify their contents and run taxonomy lookup and TSV fallback outside the checkout |
| `npm run test:package -- --live` | Also run four bounded searches using the first archive's derived category/value filters |
| `npm run test:plugin` | Install from the local marketplace in a temporary Codex profile and verify the enabled skill and server declaration |
| `npm run test:plugin -- /path/to/extracted-local-zip --live` | Verify all eight registered tools and run English and Icelandic word-only searches through the installed plugin |
| `npm run test:mcp -- --shopping` | Live anonymous protocol and tool discovery, market lookup and two small searches |
| `npm run test:mcp -- --shopping --word-matching` | Also check word-only counts, pagination, ordering, availability, empty results and blank-query rejection |
| `npm run test:agent -- --client codex --archive dist/kaupakaupa-1.1.0-local.zip --case phone-en --output dist/evaluations/local` | Run a fresh signed-in shopping conversation and save evidence for manual review |
| `npm run package` | Build the local Codex and Claude package and its SHA-256 checksum |
| `npm run package -- --format openai-preview` | Build a review preview with OpenAI's anonymous auth metadata |
| `npm run prepare:review` | Export canonical listing, cases and release notes to `dist/review/` |

The preview uses the OpenAI submission format for MCP authentication. The portable package keeps the published Agent Plugins schema. Set matching versions in the root and Claude manifests before tagging a release. The tagged workflow produces downloadable archives and checksums and creates a draft GitHub release. It does not submit to either plugin directory. Before submission, check each directory’s policy, run shopping conversations on the installed version and verify the public listing information.

See [testing the packaged plugin](docs/testing.md) for the agent test prerequisites, temporary installation, cleanup and answer-quality checks. A successful tool call is not a successful shopping recommendation.

## Client setup steps go stale

`docs/clients.md` records the page and date each client's steps were checked against. Client menus change often. Re-check a section against its source page before you rely on it, and update the date.

## What does not belong here

No server code, no internal ticket numbers, no private repository names, and nothing about how the catalogue is built beyond what a user of the tools needs.

## Refresh the shopping taxonomy

The bundled Shopify Product Taxonomy data comes from the multilingual product-taxonomy checkout, version `2026-11-unstable` at `f262ea76`. Its license ships alongside the tables. Run `python3 scripts/build_taxonomy.py ../product-taxonomy` from the plugin root to regenerate. Only real locale directories under dist are used. Compare the locale list, counts and ID mappings before accepting a new snapshot. If upstream removes a locale, retire its obsolete TSV explicitly. Keep the excluded category roots in the helper and skill aligned with the public server.

Run `npm run test:taxonomy`, then build both packages. Keep the generated tables in the repository so installation, offline validation and CI work without the source checkout. Packaging uses DEFLATE for the tables. Compare release hashes under the same Python and zlib versions.
