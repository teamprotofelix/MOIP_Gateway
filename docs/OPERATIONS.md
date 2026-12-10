# 운영 가이드

1. `site/`의 웹 파일 또는 `docs/`, `resources/`를 수정합니다.
2. `python tools/build.py`를 실행하고 로컬 서버에서 확인합니다.
3. 이후 변경은 별도 브랜치와 PR로 관리합니다. PR의 build 작업이 통과한 뒤 병합합니다.
4. `main` 병합 뒤 Actions에서 build와 deploy의 성공 여부를 확인합니다.
5. 홈페이지, quality.html, 404, 이미지, 언어/테마 등 존재하는 UI 기능, PWA 및 외부 링크를 점검합니다.

`site/` baseline 파일을 삭제하거나 이름을 바꾸는 경우 `tools/build.py`의 baseline 정책도 검토해야 합니다. `migration/legacy-lock.json`은 원본 이력으로 유지하세요. `sw.js`의 캐시 이름은 향후 사이트 변경 시 캐시 갱신 필요성을 검토해 변경합니다.

CI는 로컬 리소스 존재 및 PWA 설정 일부를 검사합니다. 외부 링크 가용성, 모든 동적 JavaScript 참조, 실제 렌더링, 보안 취약점은 별도 검증 대상입니다. 기존 `quality.html`의 /contest, /notice, /welcomebot, /trademarkbot 경로는 소스가 없어 복구하지 않았습니다.
