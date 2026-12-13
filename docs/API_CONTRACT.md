# Static API contract v1.0.0

Each data resource has apiVersion, gatewayVersion, environment, schemaVersion and data. The resource index is the explicit machine-readable static GET contract; published Draft 2020-12 JSON schemas describe each response. No dynamic REST server is provided. Existing required fields, types, meanings and IDs must remain compatible within v1; breaking changes require a new major path. Unknown properties are rejected by current schemas; compatible optional additions must be versioned and documented.

Build validation uses jsonschema, local schema definitions and cross-reference validation from the existing registry, knowledge and observation pipelines. Browser schema checking covers only the constrained generated schema dialect; unknown keywords fail closed. Browser verification does not independently verify source provenance or semantic cross-references.

Rollback: revert the reviewed release via a new PR and run the existing Pages workflow. Keep environment-specific observation histories separate. The deployment must not modify monitoring policy or production main during preview.
