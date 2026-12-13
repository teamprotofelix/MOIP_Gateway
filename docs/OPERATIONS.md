# 운영 가이드

| 환경 | 저장소 | 브랜치 | 주소 |
| --- | --- | --- | --- |
| 검토 | [MOIP_Gateway_PR](https://github.com/teamprotofelix/MOIP_Gateway_PR) | `main` | [gateway-pr.moip.ai.kr](https://gateway-pr.moip.ai.kr/) |
| 운영 | [MOIP_Gateway](https://github.com/teamprotofelix/MOIP_Gateway) | `main` | [moip.ai.kr](https://moip.ai.kr/) |

운영 저장소의 작업 브랜치에서 PR을 열면 Actions가 빌드와 회귀 테스트를 수행합니다. Actions 실행의 Artifacts에서 `moip-gateway-pr-<번호>`를 7일간 내려받을 수 있습니다. 검토하려는 동일한 소스를 검토 저장소의 `main`에 반영하면 검토 사이트에 배포됩니다. 운영 PR 승인과 병합 후 운영 저장소의 `main`에서 운영 사이트가 배포됩니다.

각 저장소의 Settings → Pages에서 Source를 **GitHub Actions**로 선택하고 해당 환경의 Custom domain을 설정합니다. 검토 주소의 DNS CNAME은 `teamprotofelix.github.io`입니다. Pages의 DNS 검사와 HTTPS 설정을 확인합니다.

## 로컬 검증

```sh
python -m pip install -r requirements-build.txt
python tools/build.py --preview
python -m unittest discover -s tests
node --test tests/service-worker.test.cjs
python -m http.server 8000 --directory dist
```

홈과 `/quality.html`의 서비스 링크, 검색·필터·언어 전환을 확인합니다. 홈페이지를 연 뒤 브라우저를 오프라인으로 전환해 홈과 품질 페이지가 다시 열리는지 확인합니다. 검토 배포가 원하는 버전인지 보려면 [검토 버전 정보](https://gateway-pr.moip.ai.kr/version.json)를 확인합니다.

빌드는 배포 파일의 내용으로 서비스 워커 캐시 버전을 계산합니다. 서비스 워커는 배포 파일을 사전 저장하고, 네트워크 장애 시 현재 릴리스에서 해당 파일을 찾아 표시합니다. 외부 서비스의 가용성은 각 사이트에서 확인합니다.

검토 환경만 먼저 되돌리려면 검토 저장소에서 문제가 있는 변경 커밋을 revert하고 배포 결과를 확인합니다. 운영 롤백도 같은 방식으로 운영 저장소의 PR을 통해 진행합니다.

Navigator 변경 후 `python -m unittest discover -s tests` 및 `node --test tests/*.test.cjs`를 실행하고 preview 빌드를 확인합니다. 운영 전환은 별도 승인 후 PR 병합으로 수행합니다.

## Ecosystem integration

[스냅샷, 연합형 매핑, 데이터 경계 및 갱신 절차](ECOSYSTEM.md). 기존 추천 점수·공개 API는 변경하지 않습니다.

### Preview-only post-deployment verification

After Pages deployment in MOIP_Gateway_PR, the workflow checks the exact checkout, rebuilds preview, waits for the candidate version and content-hashed worker, compares all non-hidden artifact bytes against the deployed HTTPS origin and runs both Chromium suites on that origin. This job never runs against production. Its failure means live preview verification is incomplete, even if Pages deployment succeeded.

## Observatory operations

The shared Pages workflow schedules only production main; preview can dispatch manually with observe=true. See [OBSERVATORY.md](OBSERVATORY.md) for recovery and retention.

## Knowledge Center

[Knowledge Center guide](KNOWLEDGE.md). Public documents and metadata are published separately from service recommendations and observation data.
