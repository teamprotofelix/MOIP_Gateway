# Ecosystem Integration v0.6.0

Gateway is an entry point; EQAI hosts service guidance; EQAI Ecosystem owns knowledge and reasoning; TeamProtoFelix HQ introduces development and research. Independent deployments remain independent. No runtime data exchange, remote code, query sharing, credentials or personal data.

Source: EQAI Ecosystem v1.0.0, d3e676ed28adfb6df0576569dd13d43fc8beea28de3f56d41543dcb4ac340750. 29 selected services, 59 registered service/domain relations, 12 verified metadata identities, 1 unresolved Marie URL pair. LOGOS-01 excluded as a candidate in this snapshot; proposed edges and agent/concept endpoints excluded to avoid replicating Explorer. Research projects are prototypes, not official legal systems. HQ and legacy partner URL equivalence is not asserted.

The upstream publication policy uses SHA-256 of Git blob header + bytes. Raw file digests and canonical derived snapshot digest are recorded separately. Only the three consumed public inputs were checked, not every upstream file. Integrity is not authorship, health, permission, implementation version or availability. Source descriptions and classifications are not runtime assertions. English/Japanese use existing Gateway translations where mapped; other entries show source English title and explicitly marked Korean original. Existing service registry, API, intents and recommendation scoring remain unchanged.

## Refresh (manual PR)
From an approved local EQAI Ecosystem checkout, review mappings and update their source commit. Run:

```sh
python tools/update_ecosystem.py /path/to/EQAI_Ecosystem --commit <approved-sha> --date YYYY-MM-DD --mappings /path/to/reviewed-mappings.json --output /path/to/new-review-directory
```

The tool rejects dirty source inputs, checks policy hashes, writes a new directory after validation, and reports changes. Review and copy the three registry files in one PR. Never auto-deploy. Normal builds are offline and validate schema, hash, references and mappings.

## UI and rollback
Six domain links filter a single service list. Without JavaScript, all cards and domain descriptions are visible. CSS animation is finite, pauses while hidden and respects reduced motion. New pages and assets enter existing precache; origin and storage keys are unchanged. Offline metadata is not external service availability. Explorer capabilities link to the main entry point rather than guessing subpaths. Roll back by reverting the change in a reviewed PR; preview can be reverted independently. No production deployment before approval.
