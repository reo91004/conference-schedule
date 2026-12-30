# conference-schedule

PACL 노션 홈에 임베드하는 학회 마감 위젯입니다.

- 일정은 [ccfddl](https://github.com/ccfddl/ccf-deadlines)에서 접속할 때마다 받아옵니다. 받아오지 못하면 `snapshot/`의 사본을 씁니다.
- CRYPTO·EUROCRYPT·ASIACRYPT는 IACR 공식 사이트의 `json/metadata.json`을 우선합니다. ccfddl에는 Rebuttal 마감일 하나만 있어서, 시작일과 Notification은 IACR 값을 씁니다. IACR 사이트는 브라우저에서 바로 읽을 수 없어 GitHub Actions(`.github/workflows/iacr.yml`)가 매일 아침 `scripts/fetch_iacr.py`를 돌려 `iacr.json`에 저장합니다. 아직 공지 전인 회차(템플릿 날짜가 남아 있는 경우)는 건너뜁니다.
- 마감 시각은 모두 한국시간(KST)으로 바꿔서 보여줍니다. Rebuttal·Notification은 원래 날짜 그대로입니다.
- 보기는 **학회별 / 목록** 두 가지(기본: 학회별)이고, 고른 보기와 기간은 브라우저에 기억됩니다.
- 연구실이 투고했던 학회와 #research-paper에 공지된 학회를 모두 보여줍니다(Security · AI · 기타). 학회가 많아 한 화면에 안 들어가면 타임라인만 세로로 스크롤됩니다.

## 논문 DB 자동화 (schedule.json)

`scripts/build_schedule.py`가 IACR·TCHES 공식 일정과 ccfddl을 합쳐 회차별 일정을 한국시간으로 `schedule.json`에 저장합니다(매일 06:17 KST, 위 IACR 워크플로에서 같이 실행).
노션 '학회 일정' DB 동기화(Claude 클라우드 예약 작업 'PACL 학회 일정 동기화', 매일 06:43 KST)가 이 파일만 읽습니다. ccfddl에 없는 학회는 extras.json에서 "notion": true 인 항목만 들어갑니다.

- Rebuttal 시작은 날짜만 공지되므로 그날 09:00 KST부터로 봅니다.
- Rebuttal 마감만 공지된 학회(ccfddl)는 시작을 7일 전으로 추정하고 `estimated: true`를 붙입니다.
- 논문 DB가 쓰는 학회 목록은 스크립트의 `OTHERS`에서 고칩니다.

## 고치는 곳

| 하고 싶은 것 | 파일 |
| --- | --- |
| 학회 추가·삭제 | `conferences.json` — ccfddl의 `conference/<분류>/<이름>.yml` 경로를 적습니다. IACR 학회는 `"iacr": "<서브도메인>"`도 적습니다 |
| IACR 일정 바로 갱신 | Actions 탭 › IACR 일정 갱신 › Run workflow |
| ccfddl에 없는 일정 (삼성휴먼테크, Supplementary 등) | `extras.json` |
| ccfddl에 없는 학회 중 다음 회차 일정이 아직 안 나온 곳 (ICISC, WISA, CISC, JCCI, KICS 하계, ICTC 등) | `extras.json`의 `tba` — 일정이 나오면 `events`로 옮깁니다 |
| 학회 이름 바꾸기 (예: CCS → ACM CCS) | `conferences.json`의 `title` |
| 한 학회의 특정 트랙 빼기 (예: ISCA Industry Track) | `conferences.json`의 `skip` |
| 공식 날짜가 늦게 반영될 때 직접 바로잡기 (예: TCHES 2027/3 연기) | `conferences.json`의 `skip`으로 옛 회차를 빼고, `extras.json`에 새 일정을 `"notion": true`로 적습니다. 위젯과 `schedule.json`에 모두 적용됩니다 |
| 사본 갱신 | ccfddl 저장소의 yml을 `snapshot/`에 덮어쓰기 |

## 노션에 넣기

노션에서 `/embed` → `https://www.reo91004.com/conference-schedule/` 를 붙여 넣습니다.
