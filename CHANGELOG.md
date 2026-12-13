# Changelog

## Unreleased — Marie AI Control Center address correction

- Simplify home, research and fallback service cards by omitting redundant hostname text while retaining the accessible service action and exact destination. Directory audience labels and technical/status/API metadata remain unchanged.

- Use the owner-confirmed new HTTPS entry point throughout the service registry, ecosystem platform links and Observatory allowlist. The Gateway/ecosystem records now resolve to one verified metadata identity and one enabled observation target (35 total, six enabled); this does not assert runtime health or public access.
- Retire the two previous monitor IDs. Validate previous evidence against its original URL before projecting only current IDs; preserve unrelated history and original data-branch commits. The new endpoint begins with no observation. To roll back after monitoring writes, restore the corresponding pre-migration observation snapshot from the data branch as a reviewed forward commit. Pinned Knowledge Center documents remain historical snapshots.

## 1.0.0 — Integrated MOIP Gateway (release candidate)

- Consolidate entry points and localized release/environment information without changing legacy routes.
- Link knowledge documents to registered services and their public JSON records; disclose ecosystem provenance on demand.
- Audit generated API schemas, manifest completeness and bytes, public references, knowledge publication and PWA boundaries; compare the pinned 0.9.0 API baseline in PR CI.
- Reject preview redirects and bound response reads to the expected artifact size.
- Restore Explorer resource and verified response on in-page back/forward navigation.
- Screen generated HTML for unsafe constructs and basic accessibility structure; reject duplicate JSON keys and incorrect schema mappings. Produce a human-readable audit summary.
- Limit the pinned 0.9.0 identity gate to PR #9; subsequent PRs compare their verified base for existing API route/schema compatibility, allowing approved data updates and additive routes. Read release-test expectations from VERSION.
- Retain the existing monitoring policy and all prior test suites. Official release requires owner approval and live production verification.

## 0.9.0 — Open Gateway Interface

- Add versioned, read-only static service, intent, capability, ecosystem, knowledge and observation projections.
- Add independent integrity manifests, generated JSON Schemas, agent discovery and localized Developer Center.
- Preserve legacy paths and isolate observation updates from the PWA revision.

## 0.8.0 — Knowledge Center

- Explicit knowledge registry, Markdown publication, deterministic multilingual search and source provenance.
- Linked research and standards references, independent local favorites and offline core documents.
- Compact source and integrity disclosures, abbreviated identifiers with full-value viewing and copying, and concise external reference cards.
- Fail closed on raw HTML comment openers in public Markdown (including literal examples); use escaped examples. Original body language, actual translations and available body language are distinct. Unpublished links render localized non-interactive notices.

## 0.7.0 — Service Observatory

- Explicit HTTPS monitoring policy, observation history, certificate and incident tracking.
- Localized observatory and linked home, Navigator and ecosystem views.
- Separate persistent data branch, serialized Pages workflow and validated offline snapshot.

## 0.6.0 — Ecosystem Integration

- 공개 정책에 고정된 생태계 스냅샷과 보수적인 서비스 ID 매핑.
- 6개 영역, 정적 생태계 안내 및 Navigator 양방향 연결.
- 기존 추천 알고리즘 및 API 보존.

## 0.5.0 — Intelligent Service Navigator

- 업무 목적 12개 및 17개 서비스의 다국어 통합 탐색.
- 로컬 규칙 기반 추천, 추천 근거, 활용 흐름, 즐겨찾기 및 최근 이용.
- 검색 문장 비저장 및 오프라인 추천.

## 0.4.0 — Gateway UX Renewal (2026-12-12)

- 주요 서비스와 품질 목록으로 바로 이동할 수 있도록 홈페이지 재편.
- 홈·서비스 검색·상태·404의 공통 레이아웃과 반응형 UI.
- 시스템·라이트·다크 테마와 한국어·영어·일본어 정적 페이지.

## 0.3.0 — Unified Service Registry (2026-12-12)

- 서비스 정보, 운영 단계, 접근 범위를 단일 JSON 카탈로그로 관리.
- JSON Schema, 서비스 ID·URL 중복, 로컬 경로·이미지 및 생성 문서 검증.
- 홈·품질 검색 목록·404·상태 페이지·Markdown·정적 JSON 카탈로그 자동 생성.

## 0.2.0 — Infrastructure Hardening (2026-12-12)

- 품질 서비스 목록에서 확인된 404 링크 4개와 전용 이미지 정리.
- 배포 파일에 따른 PWA 캐시 갱신, 캐시 격리, 오프라인 폴백 적용.
- 정적 빌드 및 서비스 워커 회귀 테스트 추가.
- 검토 저장소용 메타데이터와 PR 빌드 산출물 제공.

## 0.1.0 — Initial migration (2026-12-10)

- 기존 사이트 운영 파일 선별 및 원본 커밋 고정.
- 정적 소스와 저장소 안내 자료의 분리.
- GitHub Actions 빌드/검증/배포 워크플로 추가.
- 서비스 디렉터리 및 운영 가이드 추가.
- 도메인 변경은 저장소 소유자가 별도로 수행.

이 버전은 초기 마이그레이션 패키지이며 실제 운영 배포 완료를 의미하지 않습니다.
