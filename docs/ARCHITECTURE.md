# 아키텍처

```mermaid
flowchart TD
  A[MOIP Gateway main] --> B[README / docs / resources]
  A --> C[site source]
  R[Service registry and schema] --> D
  C --> D[GitHub Actions validation and build]
  D --> E[dist artifact]
  E --> F[GitHub Pages]
  F --> G[moip.ai.kr]
```

`site/`에 HTML·CSS·JavaScript가 포함된 정적 사이트입니다. 빌드는 `registry/services.json`을 검증하고 홈, 품질 검색 목록, 404 링크, 상태 페이지, 서비스 문서와 `api/services.json`을 생성합니다. `dist/`에서 페이지의 로컬 참조를 점검하고, 산출물 내용으로 서비스 워커 캐시 버전을 생성합니다. 운영·검토 빌드는 같은 소스를 사용하며 검토 환경에는 별도 메타데이터가 적용됩니다. GitHub Pages는 배포 산출물을 각 환경의 커스텀 도메인 루트에서 제공합니다.
