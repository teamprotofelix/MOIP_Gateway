# MOIP Gateway

**AI Examination Quality Gateway · Connect to Futures**

[![Pages](https://github.com/teamprotofelix/MOIP_Gateway/actions/workflows/pages.yml/badge.svg)](https://github.com/teamprotofelix/MOIP_Gateway/actions/workflows/pages.yml)
![Version](https://img.shields.io/badge/version-0.2.0-blue)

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
| `site/` | 정적 웹사이트 소스 |
| `docs/` | 운영·배포·마이그레이션·아키텍처 안내 |
| `resources/` | 서비스 및 자료 안내 |
| `migration/` | 원본 커밋, 파일 목록 및 Git blob 해시 |
| `tools/` | 정적 빌드 및 검증 |
| `tests/` | 빌드 및 서비스 워커 회귀 테스트 |
| `.github/workflows/` | CI 및 GitHub Pages 배포 |

## 빌드 및 배포

정적 소스는 `site/`에 있습니다. Python 3.10 이상과 Node.js 22를 사용합니다.

```sh
python tools/build.py
python -m unittest discover -s tests
node --test tests/service-worker.test.cjs
python -m http.server 8000 --directory dist
```

검토 사이트용 산출물은 `python tools/build.py --preview`로 생성합니다. PR은 검증과 산출물 업로드를 수행하고, 각 저장소의 `main`이 해당 환경에 배포됩니다. 도메인 및 Pages 설정은 [운영 가이드](docs/OPERATIONS.md)를 참조하세요.

## 개발 방향

- v0.1.0: 기존 웹사이트 보존 및 저장소 역할 분리
- v0.2.0: 레거시 경로 정리, PWA 안정화, 회귀 테스트, 검토 환경 구성
- 이후 검토 대상: 서비스 카탈로그, 기술자료 확충, 링크 상태 검증, 변경 이력 및 기여 가이드 개선

운영 지침과 자료는 점진적으로 추가합니다. 실제 심사자료, 개인정보, 개인 API 키, 내부 인증 정보는 공개 저장소에 올리지 않습니다. 별도의 라이선스는 소유자가 결정하기 전 임의로 부여하지 않습니다.

## 변경 이력 및 문의

[CHANGELOG](CHANGELOG.md) · [Issues](https://github.com/teamprotofelix/MOIP_Gateway/issues) · [원본 저장소](https://github.com/teamprotofelix/teamprotofelix.github.io)
