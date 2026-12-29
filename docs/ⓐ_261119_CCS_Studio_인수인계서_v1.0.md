# CCS Studio (`kaycomm21/ccs-studio`) v2 운영 인수인계서 ⓐ

> **작성일**: 2026-11-19 (2026-12-29 최종 배포 정합 반영) · **라이브 URL**: https://kaycomm21.github.io/ccs-studio/  
> **대상 저장소**: `kaycomm21/ccs-studio` (Public, Pages `workflow` 배포)  
> **AI 엔진**: Google AI Studio `GEMINI_API_KEY` 단일 체계 (`gemini-2.5-flash`, `x-goog-api-key` 헤더)

---

## 1. 시스템 아키텍처

| 계층 | 주요 구성 | 역할 |
|---|---|---|
| **설정 정본** | `config/scoring.yaml`, `radar/config.py` | 쿼터·보존일·배점·쇼츠 키워드·뉴스 채널 필터·캘리브레이션·그룹 규칙 중앙화 |
| **백엔드 파이프라인** | `radar/export/` (6모듈), `radar/services/` (4모듈), `radar/llm.py`, `radar/collect.py`, `radar/metrics.py`, `radar/autopkg.py`, `radar/calibrate.py` | 수집·AI 적합도 채점·패키지/A·B 3세트·주간 성과 리포트·경쟁 채널 벤치마크·정적 JSON 빌드 |
| **자동화 워크플로** | `.github/workflows/{ci,daily,verdict,analyze,blog,gemini-check}.yml` | 일간 수집/배포(KST 06:17), 단건·일괄 Cue 판정, 채널 추가, 글공방/부자아이, AI 키 진단 |
| **프론트엔드 SPA** | `web/src/App.tsx`, `web/src/pages/` (17개 `React.lazy` 페이지), `lib/`, `hooks/`, `components/`, `style.css` | Monokai AA 다크 테마, `#/` 관제탑(핵심 5탭 + `⋯ 더보기`), 모바일 `<900px` 하단 5+1 탭바 |
| **데이터 저장소** | `data` 브랜치 (`radar.db.gz`, `*.json`, `learned_weights.json`) | 히스토리 없는 단일 최신 스냅샷 유지, 주 1회 `VACUUM` + 고아 레코드 연쇄 정리 |

---

## 2. 트랙별 주요 변경 요약 (`A-Fix → D → B → C`)

### Track A-Fix (안정화 · 보안 · 데이터 격리)
- **워크플로 정비**: `analyze.yml`에서 `data` 브랜치 전체 `*.json` 복원, `verdict.yml`/`daily.yml`/`blog.yml` `git push` 실패 감지(`exit 1`), 공통 concurrency group(`ccs-studio-main`) 적용, `done.json` 최소화, `blog.yml` 라벨 라우팅 및 블로그 초안 Artifact 비공개 보관.
- **국내/해외 지표 격리**: `radar/export/scoring.py`, `charts.py`, `trends.py`에서 국내 차트(`category_id NOT LIKE '%:%'`)만 국내 지표·홈·트렌드에 반영하고 `- Topic` 자동생성 채널 제외.
- **보안·정확성 패치**: `blog.py`/`kids.py` Path Traversal 및 연령 화이트리스트 차단, 외부 `href` `^https?://` + `encodeURI` 검증, `age_days == 0` Falsy 버그 수정, `brave_buzz`의 기존 `fit`/`model` 보존, `bids.py` `resultCode=="00"` 검증·페이지네이션·지역 경계 정규식(`고령(?!자|화|층|인)`), `quota.spend` 커밋, `utf-8` 인코딩 명시.
- **프론트 P0~P2**: `BlogStudioPage` 7KB 초과 시 클립보드 자동 복사 + 짧은 Issue Fallback, `lib/storage.ts` `"null"`/손상 JSON 방어, `ErrorBoundary`, `safeDecode`, `splitHash`(`indexOf("?")`), `api.ts` 실패 캐시 삭제, `useData` cleanup, `CalcPage` 에러 표시, `Number.isFinite` 포맷 가드, KST 월 계산, `RankPage` null 안전 정렬, `Charts` 1포인트 점 렌더.

### Track D (설정 중앙화 · 모듈 분해 · 성능 · DB 경량화)
- ~60개 임계치·배점·가중치·키워드를 `config/scoring.yaml` 및 `radar/config.py` 단일 로더로 통합.
- `export.py`를 `radar/export/{__init__,scoring,queue,channels,charts,summary}.py`로, `__main__.py`를 `radar/services/{daily_svc,verdict_svc,content_svc,report_svc}.py`로 분해.
- `daily`/`enrich`/`localize`/`add-channel`에 `--no-export` 도입해 `daily.yml`에서 최종 `export` 1회화 및 단계별 타이밍 로그(`⏱ ...s`) 출력, `localize` 기존 `video_id` 캐시 재사용, `collect_recent_videos` 당일 ID `set` 프리로드 + `try/finally flush`.
- `prune`에 고아 `video_daily`·`ai_teardown` 연쇄 삭제 및 월요일(`--vacuum`) `VACUUM` 추가, `rankings.json`·`charts.json` 경량화.

### Track B (생산 흐름 · 점수 보정 · 가중치 학습 · 신규 기능 4종)
- **생산 흐름**: Cue 클릭 시 채널 그룹 선택 + 되돌리기 지원, `PackagesPage` `source.json` `source_id` 매칭·POSIX 경로·상태 탭(`진행중`/`대기 Cue`/`완료`)·독립 7단계 체크박스·앱 내 파일 미리보기/전체 복사·로컬 CC 렌더 지시어 복사, `autopackage` 완료 시 `production_queue.json` 상태 자동 전이.
- **점수 보정**: 61~180초 쇼츠 판정 보강(`#short`, `shorts`, `쇼츠`, `#reels`, `#tiktok`, `#fyp`, `#viral`, `세로영상`) 및 기존 DB 소급 보정, 급상승 국내/해외 탭(기본 국내) + 방송·뉴스 클립 숨기기 토글(기본 ON), `log1p(min(multiple, 100)) * log10(views)` 폭발 완화, `rework_score` 100점 정규화(`norm`), AI 그룹 확정 후 실측 RPM 적용, `small_bonus` 명시, `fit <= 5` 저적합 강등, 규칙/AI 그룹 불일치 병기.
- **가중치 학습 (`calibrate`)**: `verdicts.json` 양성(`queue`) vs 음성(`drop`/`exclude_channel` + 7일 경과 미판정) 각 20건 이상 충족 시 ±15% 클램프 `data/learned_weights.json` 자동 반영, 미달 시 표본 진행률 표시.
- **신규 기능 4종**:
  1. **주간 성과 리포트**: 판정·큐·패키지 완료율·30일 전환율·중단 후보를 관제탑 위젯 및 월요일 `weekly` Issue에 자동 포함(쿼터·AI 0).
  2. **썸네일·제목 A/B 3세트**: `autopkg` 기존 프롬프트 통합(추가 AI 호출 0회) + `PackagesPage` 3세트 카드/복사.
  3. **경쟁 채널 업로드 주기·포맷 분석**: DB 기반 그룹별 최적 롱폼 길이·업로드 간격·쇼츠 비율·우세 포맷을 `RankPage`·`ChannelPage`에 표시(쿼터·AI 0).
  4. **Cue 원클릭 일괄 판정 바구니**: `CartDrawer`로 여러 건을 담아 GitHub Issue 1회로 일괄 Cue(`verdict.yml` 단건/배열 JSON 동시 지원).

### Track C (IA · 관제탑 · 모바일 375px · Monokai AA · Lazy 분리)
- 기본 진입 `#/` = 관제탑(`#/cockpit` 별칭, 유튜브 홈은 `#/yt`), 핵심 5탭 + `⋯ 더보기`(발굴 6 / 도구 3 / 공방·정의 2), 모바일 `<900px` 하단 고정 5+1 탭바 + 더보기 바텀 시트.
- 상단 생산 퍼널 요약 바 + 오늘 할 일 3개 액션 카드 + 접이식 월 수익 입력/`localStorage` 목표 설정 + 금액 마스킹 토글.
- Monokai AA 보정(`--muted: #a6a69e`, Cue 독점 `--cue: #d81b60`, 활성 `--accent: #66d9ef`/`#24393e`, 경고 `--hot-fg: #ff6b9d`), 죽은 CSS 제거, 모든 버튼·칩·네비 최소 44px 터치 타깃, `EmptyState` 공통 컴포넌트 전 메뉴 적용, `pages.tsx` → `pages/*.tsx` 17개 `React.lazy` 청크 분리.

---

## 3. 시크릿 및 보안 정책

| 시크릿명 | 필수 여부 | 용도 | 비고 |
|---|---|---|---|
| `GEMINI_API_KEY` | 필수 | Google AI Studio (`gemini-2.5-flash`) | 헤더 `x-goog-api-key` 전달, 단순 채점 `thinkingBudget: 0`, 429 백오프+서킷 브레이커 |
| `YOUTUBE_API_KEY` | 필수 | YouTube Data API v3 | 일 8,000유닛 예산 상한 |
| `DATA_GO_KR_KEY` | 선택 | 나라장터 입찰공고 실데이터 | 미등록 시 fixture 4건 표시 (Decoding 키 등록 필요) |
| `BRAVE_API_KEY` | 선택 | 24시간 웹/뉴스 이슈화 보강 | 일 30 / 월 950회 상한 |
| `MY_PROJECTS_YAML` | 선택 | 입찰 수행 실적 키워드 매칭 | 공개 저장소 커밋 금지 |

- **공개 저장소 비커밋 보호(`.gitignore`)**: `exports/mychannel/`, `config/rpm_measured.yaml`, `exports/proposals/`, `.env*`, `web/public/data/`, `*.tsbuildinfo`.
- 블로그 초안은 `main`에 커밋하지 않고 GitHub Actions Artifact로 30일간 보관합니다.
- 개인 월 목표 금액·기한·수익 기록은 브라우저 `localStorage`에만 저장되며 코드에 하드코딩하지 않습니다.

---

## 4. 운영 · 수동 실행 · 테스트 명령

- **수동 화면/데이터 재생성 배포 (쿼터 0)**:
  ```bash
  gh workflow run daily.yml -R kaycomm21/ccs-studio -f mode=export
  ```
- **AI 키 진단**:
  ```bash
  gh workflow run gemini-check.yml -R kaycomm21/ccs-studio
  ```
- **오프라인 백엔드 테스트**:
  ```bash
  python -m pytest -q
  ```
- **웹 빌드**:
  ```bash
  cd web && npm ci && npm run build
  ```
  *(Windows 환경에서는 경로에 특수문자가 포함되지 않은 별도 임시 복사 경로에서 실행 권장)*

---

## 5. 트러블슈팅
- **AI 채점이 멈춘 경우**: `gemini-check.yml`을 실행해 HTTP 응답 코드(429 쿼터 또는 403 권한)를 확인하세요. 429 발생 시 서킷 브레이커가 자동으로 열려 연쇄 오류를 막습니다.
- **패키지가 `대기 Cue`에 남아 있는 경우**: `GEMINI_API_KEY` 등록 여부를 확인하고, `autopackage`는 매일 06:17 최대 3건, Cue Issue 직후 최대 5건 자동 실행됩니다.
- **로컬 `localStorage` 초기화가 필요한 경우**: 브라우저 개발자 도구 Application → Local Storage에서 `ccs.*` / `radar.*` 키를 삭제하면 안전하게 초기화됩니다.
