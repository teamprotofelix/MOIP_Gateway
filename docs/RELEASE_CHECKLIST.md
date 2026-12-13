# Release approval checklist

- [ ] Pinned 0.9.0 baseline and candidate CI passed; no unapproved API change.
- [ ] Integrated audit, deterministic build and all previous regression suites passed.
- [ ] Preview source fingerprint and all live response bytes match; browser journeys checked.
- [ ] No unresolved P0/P1; no public-data leak or critical security/accessibility defect known; record untested scopes and residual P2/P3.
- [ ] Compare site/API/precache size and build time with 0.9.0; document material regressions.
- [ ] Review physical installed PWA, screen-reader and rollback limitations; never mark untested as passed.
- [ ] Owner approves merge; production deploy and HTTP checks independently verified.
- [ ] Only after separate owner approval publish tag and release at approved main commit.

Audit PARTIAL means automated checks did not cover every approval criterion. FAIL blocks. The JSON report and human-readable summary are CI artifacts, not public website assets. Static safety checks screen generated HTML, common credential patterns and basic accessibility structure only; no claim of complete DLP, WCAG conformance or independent security assessment.

The pinned 0.9.0 identity comparison is specific to PR #9. Subsequent PRs use their actual verified base for API route/schema compatibility, not immutable historical catalog data. Review changed public records separately and preserve the full candidate audit.
