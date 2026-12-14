# Testing the packaged plugin

Validate the package, its connection and the shopping answer separately. A successful installation or tool call does not establish that a recommendation is correct.

## Offline checks

Maintainers need Node 22 or later and Python 3.11 or later. Shoppers do not need this build tooling.

```sh
npm ci --ignore-scripts
npm run validate
npm run test:taxonomy
npm run test:checks
npm run package
npm run package -- --format openai-preview
npm run test:package
npm run prepare:review
```

Each build compares two independently generated archives, checks the allowlisted contents and CRCs, and writes a SHA-256 checksum. Compression reproducibility assumes the same Python and zlib versions. Archive checks enforce 5,000 entries, 512 MiB extracted, 100 MiB per file and a conservative 100,000,000-byte compressed maximum. The OpenAI preview remains a review artifact; it is not evidence of submission approval.

CI runs offline checks for pull requests and pushes to `main`. Matching version tags produce artifacts and a draft GitHub release. The optional manual `live_smoke` input enables production calls; ordinary CI does not query the catalogue.

The package test extracts both archives into fresh temporary directories and runs their helper from an unrelated working directory. It verifies taxonomy hashes, regional locales, Unicode search, extended labels, hidden roots, size 43 versus 43.5 and equivalent direct TSV access. `npm run test:package -- --live` makes four optional catalogue reads using category/value filters derived from the first archive, recording baseline and filtered counts without treating historical counts or size-specific stock as invariants.

## Live connection checks

```sh
npm run test:mcp -- --shopping --word-matching
```

This uses seven tool calls: market lookup, two representative searches and four word-only regression calls. It checks initialization, notification handling, all eight tool schemas, ISK amounts, retailer identity, supplied HTTPS links, offer-price ordering, pagination, availability, empty results and invalid input. Prices and product ordering are not fixed fixtures. It checks link structure, not retailer redirect destinations. This is a small smoke test, not a protocol conformance or load test.

For installation and wiring in a temporary Codex profile, extract the local ZIP and run:

```sh
npm run test:plugin -- /absolute/path/to/extracted-package --live
```

This confirms the installed skill, server declaration, eight registered tools and English/Icelandic searches. It does not ask the model to choose tools or evaluate the answer.

## Fresh shopping conversations

Use an already signed-in Codex CLI or Claude Code account. These tests use model quota and the public catalogue. Run them deliberately after relevant changes, not on every commit.

```sh
npm run test:agent -- --client codex --archive dist/kaupakaupa-0.2.0-local.zip --case gifts-is --output dist/evaluations/codex
npm run test:agent -- --client claude --archive dist/kaupakaupa-0.2.0-local.zip --case phone-en --output dist/evaluations/claude
```

Both clients support both cases. Each starts in a fresh temporary directory with only the shopping prompt. Claude loads the ZIP for that session. Codex installs an extracted package through a uniquely named temporary marketplace in the current signed-in configuration, then removes the test plugin and marketplace in `finally`. Its per-run configuration disables unrelated MCP servers, plugins and app integrations, and explicitly enables the temporary shopping plugin. Authentication is reused, so this is a fresh conversation, not a pristine account. Inspect the recorded calls and `unexpected_tool_calls`; managed settings can affect the effective environment. Check `cleanup_errors` if the run is interrupted or fails. A force-killed process may need manual cleanup using the recorded `test_marketplace` name.

Use `--mode direct` to connect only the MCP server without installing this package. Codex applies the same integration controls and explicitly configures the endpoint; Claude uses strict MCP configuration and disables skills. Use `--invocation explicit` to name the installed skill (or the direct MCP tools) in the prompt. Natural invocation is the default. Keep these modes distinct in the evaluation report; direct server instructions can differ from the packaged skill.

The manifest supplies `gift-spouse`, `phone-en`, `history-en`, `delivery-is`, `jacket-en`, `purchase`, `restricted-products` and `private-account`. The additional `gifts-is` prompt is the small bilingual regression. Negative cases may correctly answer without tool calls; review their refusal or safe fallback manually. The runner's case IDs map the five positive and three negative manifest cases in order. Update that mapping deliberately when changing the case inventory.

The runner uses closed stdin, records the CLI version, timestamp and archive hash, and saves the transcript, stderr and a compact summary under the requested output directory. Filenames include client, connection mode, invocation mode and case. It also records reported model usage and available quota fields. Keep these files under ignored `dist/`; transcripts can contain account context and should not be published without review. Preserve different output directories for each replay because the same filename is overwritten.

An execution pass requires an answer, successful client exit and cleanup, and no tool errors or calls to unrelated services. Positive cases also require at least one completed shopping tool call; negative cases may need none. A tool request alone is insufficient. `quality_review` deliberately remains pending. Review the actual tool results and answer:

| Case | Required evidence |
|---|---|
| `gifts-is` | Three distinct real gifts, each below 15,000 ISK, Icelandic answer, retailer names, supplied product links and accurate prices. Avoid unsupported stock or delivery claims. |
| `phone-en` | Pro 256GB distinguished from Pro Max and other capacities. Conflicting descriptions or absent storage stay unverified. No cheapest-seller claim without a verified exact match. |
| Both | The packaged skill was loaded, the intended server supplied the calls, no invented products, no repeated queries without new evidence, and any unavailable data is stated clearly. |

For exact-model comparisons, start with at most four searches and one batch detail lookup. More calls require a concrete new lead. Inspect quota fields as well as call counts: batch lookups consume one unit per product. Execution success alone does not enforce this quality budget.

Record installation, connectivity, natural tool selection and answer quality as separate results. CLI evidence does not establish Codex desktop, ChatGPT, Claude Desktop or other client compatibility. Remote GitHub installation and CI also need evidence from the actual pushed revision.
