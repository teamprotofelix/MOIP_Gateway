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

`site/`에 HTML·CSS·JavaScript가 포함된 정적 사이트입니다. 빌드는 로컬 참조를 검증한 뒤 `dist/`에 복사하고, 배포 파일의 내용에 따라 서비스 워커 캐시 버전을 생성합니다. 운영·검토 빌드는 같은 소스를 사용하며 검토 환경에는 별도 메타데이터가 적용됩니다. GitHub Pages는 배포 산출물을 각 환경의 커스텀 도메인 루트에서 제공합니다.
