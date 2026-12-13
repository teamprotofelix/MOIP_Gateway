# MOIP Gateway

**Integrated Intelligence Platform · One Gateway. Connected Intelligence. Trusted Knowledge.**

[![Pages](https://github.com/teamprotofelix/MOIP_Gateway/actions/workflows/pages.yml/badge.svg)](https://github.com/teamprotofelix/MOIP_Gateway/actions/workflows/pages.yml)
![Version](https://img.shields.io/badge/version-1.0.0-blue)

[웹 서비스 접속](https://moip.ai.kr/) · [서비스 디렉터리](resources/SERVICES.md) · [운영 가이드](docs/OPERATIONS.md) · [마이그레이션](docs/MIGRATION.md)

## MOIP Gateway란?

MOIP Gateway는 특허·상표·디자인 심사품질 분야의 AI 서비스, 규칙 기반 진단, 에이전트, 연구 프로젝트를 탐색할 수 있는 연결 관문입니다. 웹사이트는 이용자를 각 서비스로 연결하며, 이 저장소는 프로젝트의 구조와 운영 방법, 기술자료를 제공하는 개발·지식 관문을 지향합니다. 본 저장소 자체가 각 서비스를 실행하거나 심사 결과를 결정하는 것은 아닙니다.

## 서비스 카탈로그

[서비스 디렉터리](resources/SERVICES.md) · [서비스 검색](https://moip.ai.kr/quality.html) · [운영 단계](https://moip.ai.kr/status.html) · [JSON](https://moip.ai.kr/api/services.json)

[`registry/services.json`](registry/services.json)에 서비스 정보와 노출 위치를 관리합니다. `home` 항목은 홈과 404의 주요 서비스, `directory` 항목은 품질 페이지의 검색·필터 목록에 표시됩니다. 카드 순서는 카탈로그의 배열 순서를 따르며, 품질 페이지는 운영 중 항목을 베타 항목 앞에 표시합니다. 상태 페이지는 카탈로그에 명시된 운영 단계와 접근 범위를 표시합니다.

카탈로그를 수정한 뒤 `python tools/build.py --update-service-docs`를 실행하고 갱신된 문서를 함께 커밋합니다. 빌드는 JSON Schema와 서비스 ID·URL 중복, 로컬 경로·이미지, 생성 문서 일치 여부를 검사합니다.

## 저장소 이용 안내

| 경로 | 내용 |
| --- | --- |
| `site/`, `templates/` | 페이지 템플릿, 공통 레이아웃 및 정적 자산 |
| `locales/` | 한국어·영어·일본어 UI 번역 |
| `docs/` | 운영·배포·마이그레이션·아키텍처 안내 |
| `registry/`, `schemas/` | 서비스 카탈로그와 JSON Schema |
| `resources/` | 생성된 서비스 디렉터리 및 자료 안내 |
| `migration/` | 원본 커밋, 파일 목록 및 Git blob 해시 |
| `tools/` | 정적 빌드 및 검증 |
| `tests/` | 빌드 및 서비스 워커 회귀 테스트 |
| `.github/workflows/` | CI 및 GitHub Pages 배포 |

## 빌드 및 배포

빌드는 기본 한국어 페이지와 `/en/`, `/ja/`의 번역 페이지를 같은 템플릿에서 생성합니다. 언어 전환은 페이지와 섹션을 유지하며, 테마는 시스템 설정을 따르거나 라이트·다크로 지정할 수 있습니다. Python 3.12과 Node.js 22를 사용합니다.

```sh
python -m pip install -r requirements-build.txt
python tools/build.py
python -m unittest discover -s tests
node --test tests/*.test.cjs
python -m http.server 8000 --directory dist
```

검토 사이트용 산출물은 `python tools/build.py --preview`로 생성합니다. PR은 검증과 산출물 업로드를 수행하고, 각 저장소의 `main`이 해당 환경에 배포됩니다. 도메인 및 Pages 설정은 [운영 가이드](docs/OPERATIONS.md)를 참조하세요.

## 개발 방향

- v0.1.0: 기존 웹사이트 보존 및 저장소 역할 분리
- v0.2.0: 레거시 경로 정리, PWA 안정화, 회귀 테스트, 검토 환경 구성
- v0.3.0: 공통 서비스 카탈로그, JSON Schema 검사, 페이지·문서·JSON 생성
- v0.4.0: 홈페이지 개편, 공통 반응형 디자인, 테마 및 한·영·일 UI
- v0.5.0: Intelligent Service Navigator
- v0.6.0: Ecosystem Integration
- v0.7.0: Service Observatory
- v0.8.0: Knowledge Center
- v0.9.0: Open Gateway Interface
- v1.0.0: 통합 릴리스 후보, 교차 감사 및 호환성 검증

[릴리스 노트 초안](docs/RELEASE_1.0.0.md) · [승인 체크리스트](docs/RELEASE_CHECKLIST.md) · [유지관리](docs/MAINTENANCE.md) · [복구](docs/RECOVERY.md) · [로드맵](ROADMAP.md)

운영 지침과 자료는 점진적으로 추가합니다. 실제 심사자료, 개인정보, 개인 API 키, 내부 인증 정보는 공개 저장소에 올리지 않습니다. 별도의 라이선스는 소유자가 결정하기 전 임의로 부여하지 않습니다.

## 변경 이력 및 문의

[CHANGELOG](CHANGELOG.md) · [Issues](https://github.com/teamprotofelix/MOIP_Gateway/issues) · [원본 저장소](https://github.com/teamprotofelix/teamprotofelix.github.io)

## Intelligent Service Navigator

업무 목적별 로컬 추천 및 전체 서비스 검색을 제공합니다. [설계 및 사용법](docs/NAVIGATOR.md).

## Ecosystem Integration

[연합형 생태계 안내](docs/ECOSYSTEM.md) · [Ecosystem](https://moip.ai.kr/ecosystem.html)

## Service Observatory (v0.7.0)

```text
Gateway registry + approved Ecosystem snapshot
          | explicit monitoring policy
          v
GitHub Actions HTTPS/TLS probes --> observatory-data branch
          | validated snapshot + source main
          v
Pages --> Observatory / Navigator / Ecosystem / Home
```

See [Observatory policy and operations](docs/OBSERVATORY.md). External HTTP observations are not a guarantee of internal service functionality.

## Knowledge Center (v0.8.0)

[Knowledge Center guide](docs/KNOWLEDGE.md) · [Knowledge Center](https://moip.ai.kr/knowledge.html). Selected public engineering documents, pinned source references, offline deterministic search and local-only preferences. Not an official legal guidance system.

## Open Gateway Interface (v0.9.0)

Static read-only API v1.0.0: [Developer Center](https://moip.ai.kr/developers.html), [discovery](https://moip.ai.kr/api/v1/index.json), [implementation guide](docs/OPEN_GATEWAY.md), [contract](docs/API_CONTRACT.md). No remote execution, MCP or server-side search.

The Developer Center requires an independent resource-to-schema mapping, manifest scope, unique paths, publication ID and build-pinned schema digests before accepting data. Manifest files do not have self hashes; raw schema files are not meta-schema validated in the browser. These checks are not signatures or proof of source authenticity. The v1 Observatory projection reports currently excluded targets with no current measurements, statistics or incidents; original retained history and the legacy Observatory historical view are preserved.
