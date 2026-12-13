# Recovery and rollback

Review the latest successful source and Pages deployment plus observation snapshot separately. Revert the faulty source with a normal PR, build and validate in the preview repository, and obtain owner approval before production rollback. Never force-reset main or rewrite history.

For failed or missing observations, preserve the last validated history; show staleness and rerun through approved workflow only. For invalid JSON or a non-fast-forward write, stop, inspect the environment-specific observatory-data branch, validate a known-good snapshot with the current policy, and restore using a reviewed forward commit. A successful save followed by failed deployment is not evidence of service failure. Re-run the verified build from the retained snapshot.

Redeploy the exact previous application assets and verify the content-hash worker changes and old caches are removed; preserve theme, language and favorites. Test in isolated preview or synthetic data, not by interrupting production. No full disaster recovery drill has been performed by adding this document.
