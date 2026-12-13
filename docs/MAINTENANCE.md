# Maintenance

Use a reviewed PR for catalog, intent, mapping, publication or monitoring policy changes. See [operations](OPERATIONS.md), [Navigator](NAVIGATOR.md), [ecosystem](ECOSYSTEM.md), [observatory](OBSERVATORY.md), [knowledge](KNOWLEDGE.md), [API contract](API_CONTRACT.md).

```sh
python -m pip install -r requirements-build.txt
python tools/build.py --update-service-docs
python tools/build.py --preview
python -m tools.audit_release
python -m unittest discover -s tests
node --test tests/*.test.cjs
```

When publishing updated knowledge sources, commit content first, verify exact source commit and raw SHA-256, then update the allowlisted registry. Do not expose private records or search history. Keep production and preview observation histories separate. Gateway SemVer and API contract version are separate: PATCH fixes, MINOR compatible features, MAJOR breaking changes. Document compatibility, migration and retirement before any contract change. Strict schemas can reject even added fields.

PR #9 (the 1.0.0 transition) uses the pinned 0.9.0 release identity gate. Later PRs compare the actual verified PR base commit: existing API routes, discovery metadata and strict schemas must remain unchanged; current payloads must validate against the existing schema, while approved record edits and new routes are allowed by the compatibility layer. All candidate-wide publication, reference, manifest, safety and deterministic-build checks still run. Removing routes or changing schemas requires an explicit reviewed contract migration; contract compatibility does not prove semantic equivalence of edited data. Browser and Python release assertions use the checked-out VERSION, not the remote response as their expectation.
