# MOIP Gateway

**AI Examination Quality Gateway · Connect to Futures**

[![Pages](https://github.com/teamprotofelix/MOIP_Gateway/actions/workflows/pages.yml/badge.svg)](https://github.com/teamprotofelix/MOIP_Gateway/actions/workflows/pages.yml)
![Version](https://img.shields.io/badge/version-0.1.0-blue)

[웹 서비스 접속](https://moip.ai.kr/) · [서비스 디렉터리](resources/SERVICES.md) · [운영 가이드](docs/OPERATIONS.md) · [마이그레이션](docs/MIGRATION.md)

## MOIP Gateway란?

MOIP Gateway는 특허·상표·디자인 심사품질 분야의 AI 서비스, 규칙 기반 진단, 에이전트, 연구 프로젝트를 탐색할 수 있는 연결 관문입니다. 웹사이트는 이용자를 각 서비스로 연결하며, 이 저장소는 프로젝트의 구조와 운영 방법, 기술자료를 제공하는 개발·지식 관문을 지향합니다. 본 저장소 자체가 각 서비스를 실행하거나 심사 결과를 결정하는 것은 아닙니다.

## 주요 서비스

| 서비스 | 웹사이트 | 역할 |
| --- | --- | --- |
| EQ AI 센터 | [eqai.moip.ai.kr](https://eqai.moip.ai.kr/) | 심사품질 AI 서비스 허브 |
| PEQ Rule Engine | [peqrule.moip.ai.kr](https://peqrule.moip.ai.kr/) | 규칙 기반 심사품질 진단 |
| Marie AI Control Center | [agent.moip.ai.kr](https://agent.moip.ai.kr/) | AI 에이전트 연결 |
| EQAI Skills | [서비스](https://skill.inwardis.chatgpt.site/) · [GitHub](https://github.com/teamprotofelix/EQAi_Skills) | AI 심사품질 활용 스킬 |
| 연구 서비스 | [Research](https://research.caipex.site/) · [Markush](https://markush.caipex.site/) · [MOIP Harmony](https://moipharmony.caipex.site/) | 연구 및 실험 서비스 |

링크는 이전 원본의 서비스 연결을 기준으로 정리했습니다. 각 서비스의 운영 상태나 권한은 별도입니다.

## 저장소 이용 안내

| 경로 | 내용 |
| --- | --- |
| `site/` | 기존 정적 웹사이트의 운영 소스 (초기 원본 가져오기 후 생성) |
| `docs/` | 운영·배포·마이그레이션·아키텍처 안내 |
| `resources/` | 서비스 및 자료 안내 |
| `migration/` | 원본 커밋, 파일 목록 및 Git blob 해시 |
| `tools/` | 원본 가져오기, 정적 빌드 및 검증 |
| `.github/workflows/` | CI 및 GitHub Pages 배포 |

## 빌드 및 배포

최초에 `site/`가 없다면 `python tools/import_legacy.py`로 고정된 원본을 가져오고, 생성된 `site/`를 커밋합니다. 초기 부트스트랩 상태의 CI도 동일한 원본을 가져오지만, 독립 운영을 위해 원본 소스를 반드시 저장소에 포함하는 것을 권장합니다.

```sh
python tools/build.py
python -m http.server 8000 --directory dist
```

Python 3.10 이상(권장 3.12)이 필요하며 외부 Python 패키지는 필요하지 않습니다. Pages는 Settings → Pages → Source → GitHub Actions로 설정합니다. `main` 갱신 시 검증과 배포가 실행되고 PR에서는 검증만 실행됩니다. `dist/`는 배포 산출물이며 Git에 커밋하지 않습니다.

## 개발 방향

- v0.1.0: 기존 웹사이트 보존 및 저장소 역할 분리
- 이후 검토 대상: 서비스 카탈로그, 기술자료 확충, 링크 상태 검증, 변경 이력 및 기여 가이드 개선

운영 지침과 자료는 점진적으로 추가합니다. 실제 심사자료, 개인정보, 개인 API 키, 내부 인증 정보는 공개 저장소에 올리지 않습니다. 별도의 라이선스는 소유자가 결정하기 전 임의로 부여하지 않습니다.

## 변경 이력 및 문의

[CHANGELOG](CHANGELOG.md) · [Issues](https://github.com/teamprotofelix/MOIP_Gateway/issues) · [원본 저장소](https://github.com/teamprotofelix/teamprotofelix.github.io)
