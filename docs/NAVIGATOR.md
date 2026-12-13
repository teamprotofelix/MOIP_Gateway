# Intelligent Service Navigator

업무 목적을 선택하거나 한국어·영어·일본어를 혼합해 검색할 수 있습니다. 모든 검색 및 추천은 브라우저에서 수행하며 외부 LLM/API는 사용하지 않습니다. 법적 판단이나 진단 결과가 아닙니다.

## 데이터와 알고리즘

서비스 원본은 registry/services.json, 업무 의도 원본은 registry/intents.json입니다. 각 의도는 3개 언어의 제목·설명·키워드, 우선·관련 서비스 ID, 활용 순서, 우선순위 및 제외 표현을 정의합니다. 스키마와 참조 정합성을 빌드 때 검사합니다. 서비스 추가 후 서비스 문서를 재생성하고 의도 키워드를 보완하십시오.

NFKC 및 대소문자·문장부호 정규화 후 영문 단어 경계와 한중일 문자 조합을 비교합니다. 의도 점수는 가장 구체적인 매칭 표현(35~60) 및 설정 우선순위의 소수점 보정을 사용합니다. 반복 키워드는 점수를 늘리지 않습니다. 정확한 서비스 식별자/이름은 200, 우선 서비스는 100+의도점수/10, 관련 서비스는 20+의도점수/10, 문장 속 서비스명은 90입니다. 동점은 ID 순입니다. 숫자는 확률이 아닙니다. 복수 의도 지원, 매칭 없음은 강제 추천하지 않습니다. 설명과 활용 순서는 등록 메타데이터 기반입니다.

## 개인정보 및 오프라인

즐겨찾기 및 최근 열기 ID(최대 5개)만 브라우저 localStorage에 저장합니다. 차단 시 페이지 세션 메모리에서 동작합니다. 검색문은 저장/전송하지 않고 언어 전환 시 공개 intent/category만 유지합니다. 운영과 검토는 별도 origin입니다. 오프라인에서 캐시된 안내만 가능하며 외부 서비스는 인터넷이 필요합니다. 실시간 가용성, 자동 데이터 전달, 계정 연동은 지원하지 않습니다.

## 검증 및 배포

python tools/build.py --preview
python -m unittest discover -s tests
node --test tests/*.test.cjs

기존 Pages workflow와 환경 분리를 유지합니다. 운영 배포는 PR 승인 이후 main 병합으로 수행합니다. 롤백은 해당 병합을 revert한 PR을 검토 후 병합합니다. 자연어 검색은 등록된 표현 기반이며 미등록 표현·부정·복합 문장의 이해에는 한계가 있습니다.

### 주소 검색 및 복합 의도

URL·도메인·등록된 저장소 경로(owner/repo, .git 포함)는 서비스 레지스트리에서 직접 파생한 정확 일치 별칭으로 검색합니다. 주소 형태의 입력은 자연어 키워드로 오인하지 않으며 미등록 도메인을 추천하지 않습니다. 별도 주소 목록이나 네트워크 요청은 없습니다. 복합 의도는 한·영·일의 명시적 연결 표현과 구두점으로 구절을 분리하고 제외 표현이 있는 구절만 억제합니다. 연결 표현이 없는 문장의 의미나 부정 범위를 일반적으로 분석하는 기능은 아닙니다.

## Ecosystem integration

[스냅샷, 연합형 매핑, 데이터 경계 및 갱신 절차](ECOSYSTEM.md). 기존 추천 점수·공개 API는 변경하지 않습니다.

Observatory badges are advisory only, never alter recommendation scores or remove results. See [OBSERVATORY.md](OBSERVATORY.md).

## Knowledge Center

[Knowledge Center guide](KNOWLEDGE.md). Public documents and metadata are published separately from service recommendations and observation data.
