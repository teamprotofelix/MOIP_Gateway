# 마이그레이션 및 도메인 전환 체크리스트

## 1. 원본 소스 확정

원본: `teamprotofelix/teamprotofelix.github.io`, 커밋 `a238bef4bf3f9bf289cc433b300ed16c1ba11d4a`. `migration/legacy-lock.json`의 경로, 바이트 수, Git blob SHA-1로 원본을 검증합니다. SHA-1은 Git 객체 동일성 검사입니다.

초기 제공 ZIP은 실행 환경에서 GitHub 바이너리 파일을 내려받지 못해 실제 `site/` 바이트가 포함되지 않은 부트스트랩입니다. **독립적인 이전을 위해 압축을 풀고 `PREPARE_UPLOAD.cmd`를 실행한 다음 생성된 `MOIP_Gateway_v0.1.0_UPLOAD.zip`을 사용하세요.** Python 3.10 이상 및 인터넷이 필요합니다. 기존 파일이 있으면 가져오기 도구는 덮어쓰지 않습니다.

명령행 대안: `python tools/import_legacy.py --package`. 원본 ZIP을 수동으로 받았다면 `python tools/import_legacy.py --archive <원본ZIP> --package`를 사용합니다. [고정 원본 ZIP](https://github.com/teamprotofelix/teamprotofelix.github.io/archive/a238bef4bf3f9bf289cc433b300ed16c1ba11d4a.zip).

직접 부트스트랩 ZIP만 업로드해도 Actions가 `site/`가 없는 경우 고정 원본을 임시 가져오도록 구성했습니다. 그러나 이 상태에서는 원본 저장소에 계속 의존하고 site/를 직접 편집할 수 없으므로 정식 이전 완료로 보지 않습니다. 실제 소스를 추가 커밋하세요.

## 2. 새 저장소 업로드와 사전 검증

- [ ] [새 저장소](https://github.com/teamprotofelix/MOIP_Gateway)에 업로드 ZIP의 압축 해제 내용 전체를 `main`에 커밋 (`.github/`, `.gitignore`, `site/.nojekyll` 포함).
- [ ] [새 Pages 설정](https://github.com/teamprotofelix/MOIP_Gateway/settings/pages)에서 Build and deployment → Source → GitHub Actions 선택.
- [ ] Actions → MOIP Gateway Pages → Run workflow (`main`) 실행; 자동 실행이 성공했다면 생략 가능.
- [ ] build 성공, 배포 산출물, deploy 상태 확인. 기존 사이트는 아직 유지합니다.
- [ ] 임시 프로젝트 URL은 하위 경로일 수 있어 절대경로/PWA는 정상 동작하지 않을 수 있습니다. `dist/` 로컬 루트 또는 운영 도메인으로 최종 검증합니다.

## 3. 커스텀 도메인 이전

- [ ] 현재 DNS 레코드와 기존 [Pages 설정](https://github.com/teamprotofelix/teamprotofelix.github.io/settings/pages)을 캡처·기록합니다. 기존 저장소는 삭제하지 않습니다.
- [ ] 다른 GitHub Pages 프로젝트 중 별도 커스텀 도메인이 없는 프로젝트를 확인합니다. 사용자 사이트의 커스텀 도메인 상속에 영향이 생길 수 있습니다.
- [ ] 가능하면 계정 Pages 설정에서 `moip.ai.kr` 도메인 소유권 검증을 먼저 완료합니다.
- [ ] 기존 저장소 Pages → Custom domain에서 `moip.ai.kr` 연결을 제거합니다. branch 기반 Pages라면 기존 `CNAME`의 재등록 가능성도 확인합니다.
- [ ] 즉시 새 저장소 Pages → Custom domain에 `moip.ai.kr`을 입력하고 Save합니다. GitHub Actions 방식에서는 CNAME 파일을 배포해도 설정을 대신하지 않습니다.
- [ ] DNS check와 인증서 발급을 확인한 뒤 Enforce HTTPS를 활성화합니다.
- [ ] DNS가 이미 GitHub Pages를 가리키면 대체로 변경 불필요합니다. 실제 레코드를 확인한 후 필요한 경우에만 수정합니다. `www` CNAME은 `teamprotofelix.github.io` (저장소 이름 제외), apex A 레코드는 GitHub 문서의 IP 기준입니다. 다른 서브도메인 레코드는 그대로 유지합니다.
- [ ] https://moip.ai.kr/, /quality.html, 존재하지 않는 URL의 404, PWA, 이미지, 주요 링크와 HTTPS를 점검합니다. 이전 SW 캐시 영향이 의심되면 새 브라우저 프로필에서도 확인합니다.

도메인 전환 중 일시적인 접근 장애 가능성이 있으며 무중단 전환을 보장하지 않습니다. 이전 사이트의 기존 하위 경로 /contest, /notice, /welcomebot, /trademarkbot은 원본 트리에 없으므로 작동을 보장하지 않습니다.

## 4. 롤백

새 저장소의 Custom domain 연결을 제거하고 기존 저장소에 `moip.ai.kr`을 다시 설정합니다. DNS를 수정했다면 이전 값을 복원하고 HTTPS 상태를 점검합니다. 원본 저장소와 기존 배포 설정의 기록을 유지합니다.

## 공식 문서

- [Custom domain 관리](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site)
- [Pages 배포 소스 설정](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
- [Custom domain 문제 해결](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/troubleshooting-custom-domains-and-github-pages)
