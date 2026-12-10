# 아키텍처

```mermaid
flowchart TD
  A[MOIP Gateway main] --> B[README / docs / resources]
  A --> C[site source]
  C --> D[GitHub Actions validation and build]
  D --> E[dist artifact]
  E --> F[GitHub Pages]
  F --> G[moip.ai.kr]
```

웹사이트 원본은 HTML에 CSS와 JavaScript를 포함하는 정적 구조이며 별도의 번들러를 도입하지 않습니다. 빌드는 검증 후 `site/`를 `dist/`로 복사하는 과정입니다. 최초 원본 가져오기 후에는 구 저장소와 독립적으로 수정합니다. `docs/`, `resources/`, README는 배포 대상이 아닙니다. PWA 및 기존 절대경로를 유지하므로 운영 도메인의 루트에서 사용해야 합니다.
