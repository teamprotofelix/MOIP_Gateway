# Knowledge Center · v0.8.0

## Purpose
The Gateway preserves selected public engineering documentation and connects readers to independent research projects. It does not provide official legal guidance, inference, or a stable external API.

## Registry and publication
registry/knowledge.json is an explicit reviewed catalog. Each local entry pins a source commit, path and SHA-256 of raw UTF-8 bytes. Document revision and applicable Gateway release are separate. Draft and non-public entries are excluded from generated pages and search. Review each source before registration; automated checks do not certify public suitability. Never register confidential examination materials, credentials or personal information.

Markdown is parsed at build time with markdown-it-py, with raw HTML disabled. Unsafe links and unapproved local paths are rejected or rendered as text. Mermaid remains readable source code. No CDN, remote crawling or LLM is required. See [Architecture](ARCHITECTURE.md) and [Operations](OPERATIONS.md).

## Search and language
The index uses published text, headings, title, summary and tags. Unicode normalization and bounded deterministic scores support mixed-language searches, not semantic inference. UI and metadata have Korean, English and Japanese versions. Untranslated text retains its original language. Search terms are not stored or sent to external services. Favorites and recent document IDs are origin-local.

## Sources and history
A pinned GitHub source link preserves previous source revisions. Raw SHA-256 is not a signature or evidence of factual accuracy. External references link to the original publisher rather than copying unknown-license material. Snapshot and body translation publication require additional review; never label a reference as a reproduced document. To update a local document, first commit reviewed content, then update the registry with that commit and raw hash. To withdraw a document, remove it from publication and rebuild; already downloaded copies cannot be recalled.

## Relationships and operations
Document links describe public metadata relationships, not API integration. Existing Navigator recommendations, ecosystem identity mappings and [Observatory](OBSERVATORY.md) policies are independent. Build with python tools/build.py --preview, run Python and Node regression tests, then use the review environment. Production requires a separately approved PR. The content-hashed worker precaches bounded core documents; monitoring data is excluded from the app revision. Roll back with a reviewed revert. Offline reading is not proof of external availability.

## Limitations
Only explicitly registered local bodies are searchable. External references are metadata only. No automatic translation, RAG, private document access, or unlimited historical replication. Historical source availability depends on GitHub.
