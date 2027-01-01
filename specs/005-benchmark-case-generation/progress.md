# 작업 기록 — 005-benchmark-case-generation

## 2026-12-21 20:57 · Claude Code · 실행 A (specify → clarify)
- 상태: `main`(`8ea57c94d`)에서 기능 브랜치 `005-benchmark-case-generation`을 만들고 spec·품질 체크리스트 작성, clarify 3문항 반영. `.specify/feature.json`을 005로 전환. 착수 문서 `kickoff/benchmark-case-generation.md`는 미추적 상태로 받음. 전부 미커밋.
- 결정: 사용자 승인 결정은 사용자가 밝힌 내용을 제작자가 원문·일시와 함께 옮겨 적는다(spec Assumptions, 질문 없이 기본값으로 둠).
- 다음: 커밋 승인 → 실행 B. plan에서 정할 것: 공식 카탈로그·검토 목록 형식과 선택·로드 공유 계약(`docs/architecture.md §위험과 미결정`의 이 기능 몫, 확정 후 docflow Update 안내), E01 활성 참조 조사, OMPL 환경 확인.

## 2026-12-21 (시각 미기록) · Claude Code · 실행 B (plan 조사 중)
- 상태: plan 템플릿 복사, 기존 계약·카탈로그 로더·E01 참조 조사 중. OMPL 2.0.2(`motionlab` env, Python 3.14.8, MuJoCo 3.17.0) import·RRT-Connect·PRM 정확해·콜백·MotionValidator 하위 클래스 동작 확인. `RNG.setSeed`는 프로세스에서 RNG 사용 전 한 번만 유효, 종료 시 nanobind leak 경고(종료 코드 0). 미커밋.
- 대기: 현행 Windows 앱·통신 계약에 속도 조절·seek가 없음(1배속 고정). spec FR-029·US2가 이를 "기존 기능"으로 적어 사용자 결정 필요. 추천: 범위에서 제외하고 spec을 현행 제어(시작·일시정지·재개·정지·초기화)로 고침.
- 다음: 답을 받아 spec 수정(필요 시) 후 plan 계속.
- 결정(위 대기의 답): 배속·seek는 범위에서 제외(사용자 선택). spec Clarifications·FR-029·US2-3에 반영.

## 2026-12-21 21:08 · Claude Code · 실행 B 멈춤 (plan → checklist → tasks → analyze)
- 상태: plan·research·data-model·contracts 3개·quickstart·checklists/benchmark-case-generation.md(36항목)·tasks.md(66 task) 작성. analyze CRITICAL 0. 전부 미커밋.
- 결정: 착수 문서가 위임한 항목을 research R5(seed 101/202/303, 404/505, 시도별 프로세스), R9(YAML 배치), R10(`benchmark_generated` kind), R12(프로토콜 2, 새 명령 없음)로 정함.
- 대기: (1) research R14 수용 기준 두 개 사용자 결정 — 최소 여유 거리 0.02 m(`replay.min_clearance_m`) 적용·좁은 사례 예외 승인, 대표 회피 사례 범위(추천: 기본안 그대로). tasks T004, Phase 5 시작 조건. (2) analyze HIGH H1 = 위 (1). 처리 전 실행 C의 Phase 5 착수 금지.
- 다음: 커밋 승인 → analyze MEDIUM 지적 처리 여부 결정 → 실행 C(Phase 1부터).

## 2026-12-21 21:38 · Claude Code · 실행 B 후속 (사용자 답 반영)
- 결정: 대기 (1)의 답 — 최소 여유 거리 0.02 m, 예외 없음, 좁은 공간은 양옆 여유를 0.02 m보다 크게 설계(사용자 원문: "최소 여우 거리는 0.02m로 하고 narrow 같은 경우는 애초에 유형 및 case를 만들 때 양옆 여유를 0.02m 보다 크게 설계해서 경로우회를 할 때 여유거리가 0.02m보다 작아지지 않게 해줘. 예외는 없어."). 대표 회피 사례 범위는 추천안 그대로("너가 추천한대로 진행해줘"). spec Clarifications·FR-014·SC-002·SC-004·US3-5, research R5·R14, data-model, plan, tasks T004·T022·T046에 반영. 탐색 단계 상태·edge 판정에도 0.02 m 여유를 요구하도록 R5를 정함(Core 정책 설정은 그대로). analyze H1 해소.
- 대기: analyze MEDIUM M1–M5 처리 여부(사용자 결정, 자동 수정 안 함).
- 다음: 커밋 승인 → 실행 C(Phase 1부터).

## 2026-12-21 21:43 · Claude Code · 실행 B 후속 (analyze 지적 보완)
- 요청: "analyze 지적 7개 모두 적절하게 보완 및 처리해줘."
- H1: 앞 항목에서 해소(R14 사용자 결정).
- M1: spec FR-003에 확인 가능한 색 기준(팔레트 4색, 비교 대상 색과 RGB 거리 ≥ 0.25, 실화면 승인이 최종) 추가. data-model §팔레트, catalog-format `palette`, 새 시험 task T009. 계산값은 최소 0.261(beige–linkgray), 팔레트끼리 0.289. 목표 TCP 마커 색 0.85,0.25,0.75는 새로 정한 값.
- M2: spec FR-024에 참조 위치 제한(`benchmark/scenes/`·`benchmark/cases/` 밖 거부), catalog-format 규칙, T007·T008 오류 자산·시험 추가.
- M3: T011(서비스 재전송·연속 선택), T015(presenter 단위 시험 선행), T016(Windows 연속 선택·연타) 보강.
- M4: spec FR-006에 사례별 기대 판정 결정 주체·시점(제작자가 직접 연결 실행 전 고정, 사용자 승인으로 확정) 추가. data-model, T020, T043 반영.
- M5: plan §이전 단계 계약 변경과 docflow 반영 표 추가, T018을 impact.md 형식 보고로 구체화.
- L1: tasks에 Requirement Coverage 표(FR-001–FR-039, SC-001–SC-010) 추가.
- task 번호: 팔레트 시험을 Phase 2에 넣어 T001–T067로 다시 매김(이전 T009–T066 → T010–T067).
- 체크리스트 CHK001·CHK002·CHK003·CHK014를 충족으로 표시.
- 다음: 커밋 승인 → 실행 C(Phase 1부터).

## 2026-12-21 21:49 · Claude Code · 체크리스트 확인
- 요청: "체크리스트 확인 및 체크 진행해줘."
- `checklists/benchmark-case-generation.md` 36개 항목을 spec·research·data-model·contracts·tasks와 대조. 이미 충족: CHK001–003, 012, 014, 018, 024, 025, 029, 031–035. 나머지는 근거가 없거나 모호해 보완 후 체크.
- 보완(에이전트 결정, 사용자 결정이 필요한 항목 없음):
  - spec: FR-002(구별·억지 자세는 사용자 판단 항목 + 보조 실측치), FR-004(계약 변경 필요 시 멈춤), FR-037(활성 실행 참조 정의), Edge Cases(승인 2개 미달 시 멈춤, 승인 뒤 공통 설정 해시 변경).
  - research: R4(직접 연결 위반 범주는 조밀 표본 전 구간 집합, 섞이면 `INTENT_MISMATCH`), R5(330 s = `solve` 시간 한계 합, 비정상 종료 `ERROR`, 정리 실패 시 정리 전 경로), R13(이전 설정 키 서비스 시험, 프로토콜 1 고정 Viewer 시험 추가).
  - data-model: FR-021 필드 대응, 사용자 결정별 처리(수정·교체·제외), 승격 규칙, `constraints` 의도, `external_refs`, `auto_result` 범위(물리 제외), 실측치 계산식, 관절 한계 여유, 재검증 대조 규칙, 검토 보고 핵심 실측치.
  - contracts: 실행 중 사례 변경은 앱이 막음(자동 stop 문장 삭제), 선택 중 통신 단절 처리, CLI 승격·대조 규칙 연결.
  - tasks: T012, T015, T020, T022, T023, T032 보강, 성공 기준 판정 방법 표.
- 체크리스트 36/36 체크.
- 다음: 커밋 승인 → 실행 C(Phase 1부터).

## 2026-12-21 22:00 · Claude Code · 실행 C Phase 1 (T001–T004)
- 상태: Phase 1 완료, 미커밋. 기준선 전체 시험 1,461 통과·skip 0(`validation/preflight.md`).
- 결정: 착수 전 확인에서 `spec.md`(a929465)가 `plan.md`(4f2f39b)보다 늦게 커밋됐으나, 바뀐 내용은 체크리스트 보완 문구(FR-002·004·037, Edge Cases)이고 설계 문서도 같은 커밋에서 갱신돼 plan에 영향 없음으로 판단, plan 재실행 안 함. docflow·헌법은 spec보다 이전(20:43)이라 영향 분석 불필요.
- 결정: E01 조사에서 R13 표에 없던 활성 참조 7개 파일 발견(`e01-inventory.md` 표시). R13의 활성 범위 정의에 이미 들어 있어 설계 변경 없이 Phase 6에서 처리.
- 대기: `tests/unit/test_paths.py`가 쓰는 `tests/fixtures/paths/invalid_trace_ref_*.yaml`의 갈래(R13은 과거 증거로 분류). 추천: 활성으로 보고 새 출처 표기로 교체. Phase 6(T057 무렵) 착수 전 확정.
- 다음: 커밋 승인 → 실행 C Phase 2.

## 2026-12-21 22:20 · Claude Code · 실행 C Phase 2 (T005 작성 중)
- 상태: 착수 전 확인 통과(미결정·미체크 선행 task·HIGH 지적 없음, 체크리스트 52/52). T005 시험 작성, 미커밋.
- 대기: data-model·contracts의 경로 ID `<type_id>.<case_id>.reference|direct`가 기존 `path_id` 규칙(`[a-z0-9_-]{1,64}`, `.` 불가)과 어긋남. Core 규칙 변경은 CON-006 위반이라 이 기능 표기를 고쳐야 함. 추천: `<type_id>_<case_id>_reference|direct`가 최대 15+1+40+10=66자로 64자를 넘으므로 `_ref`·`_direct`(최대 63자). 
- 다음: 답을 받아 data-model·contracts·research R12 표기 수정 후 T006.
- 결정(위 대기의 답): 경로 ID는 `<type_id>_<case_id>_ref`·`_direct`(사용자 선택, 추천안). data-model 식별자 표, research R12, contracts 두 곳 표기 수정.

## 2026-12-21 23:40 · Claude Code · 실행 C Phase 2 (T005–T016 구현, T017 전)
- 상태: T005–T016 구현, T012 `validation/e01-inventory.md` 처리 결과 기록, T018 아래 기록. 미커밋. Windows 시험(T017) 실행 전.
- 결정(에이전트, 기능 세부):
  - Windows 시험은 `tests/windows/service.yaml`(시험 카탈로그+검토 목록, `show_review: true`)을 기본 서비스 설정으로 쓴다. 오류 사례 표시 시험은 `tests/windows/service-errors.yaml`(`catalogs/windows-errors.yaml`: 정상 2개+없는 파일·장면 ID·해시·충돌 정책 해시 오류 4개). 공식 카탈로그가 빈 상태라 기존 Windows 시험이 쓰던 E01 사례·경로를 시험 카탈로그 사례·경로로 바꿨다(`win_display`, `win_editing`, `win_execution`, `win_connection`, `win_refresh`).
  - Viewer 유형 목록 맨 앞은 "준비된 장면"(기존 `scene/*`), 유형을 알 수 없는 목록 오류(`file/...`)는 맨 뒤 "Benchmark 목록 오류" 묶음.
  - 사례의 경로 목록은 그 사례의 `path_ids`만 보인다(같은 장면을 쓰는 다른 사례의 경로 제외). 준비된 장면에는 `benchmark_generated` 경로를 보이지 않는다.
  - 목표 TCP 마커는 정육면체(반변 18 mm, 목표 방향으로 회전), 참조 TCP 표식은 기존 구.
  - 같은 사례를 다시 고르면 장면이 도착할 때까지 명령을 다시 보내지 않는다. 앞선 선택의 늦은 응답(적용·거절)은 결과 문구로 보이지 않는다.
- 사실: T008·T009 시험은 모듈 초안 뒤에 썼다(시험 선행 순서 아님).

### T018 docflow 반영 안내 (impact.md 형식, plan §이전 단계 계약 변경과 docflow 반영)

## 영향 분석: 5단계 공유 계약 확정(Phase 2)
- 분류: 프로젝트 수준(분류 2, 여러 구성요소가 따르는 약속). 이 기능에 맡겨진 미결정(5단계 행 "세부 미결정")의 결과.

| 대상 | 위치 | 필요한 변경 | 처리 |
| --- | --- | --- | --- |
| docflow | `docs/architecture.md §위험과 미결정` 5단계 행 | 상태 `세부 미결정` → `확정`, 정의 위치 연결 | 사용자가 docflow Update |
| docflow | 같은 표 "Ubuntu–Windows 통신" 행 | 프로토콜 2 확장 정의 위치 추가 | 사용자가 docflow Update |
| docflow | 같은 표 "재생 입력과 결과" 행 | 경로 출처 `benchmark_generated` 확장 정의 위치 추가 | 사용자가 docflow Update |
| docflow | `§데이터·제어 흐름` 둘째 문단 | 프로토콜 2(`welcome.catalog.benchmark`, `scene.case`·`appearance`) 언급 | 사용자가 docflow Update |
| docflow | `§외부 의존성과 저장소 구조` | `benchmark/` 공식 자산 구성, `experiment/benchmark-generation/` 미추적 | 사용자가 docflow Update(`motionlab_casegen`은 Phase 3에서 생김) |
| 이전 기능 | `specs/002`·`003` contracts | 고치지 않음. 이 기능 contracts가 변경분 정본 | 없음 |

## docflow 수정 필요
- 위치: `docs/architecture.md §위험과 미결정` 공유 계약 표, "공식 Benchmark 카탈로그 및 선택·로드" 행
- 현재: "세부 미결정 · 5단계 기능 설계에서 정의"
- 제안: "확정 · [카탈로그 형식](../specs/005-benchmark-case-generation/contracts/catalog-format.md), [통신·화면](../specs/005-benchmark-case-generation/contracts/catalog-protocol.md), [데이터 모델](../specs/005-benchmark-case-generation/data-model.md), [코드](../core/motionlab_core/benchmark_catalog.py)". 확정 내용: 사례 키 `case/<type_id>/<case_id>`, 경로 ID `<type_id>_<case_id>_ref`·`_direct`, 공식 목록 `benchmark/catalog.yaml`(형식 `motionlab-benchmark-catalog/1`)·검토 목록 `benchmark/review.yaml`·유형과 팔레트 `benchmark/types.yaml`(10개 유형), 참조는 목록 파일 옆 `scenes/`·`cases/`만, 해시·모델·정책 불일치는 사례별 오류.
- 이유: Phase 2에서 형식·로더·서비스 연결이 구현·시험됨
- 분류: 2
- DEC 필요: 아니오(기능 설계 안에서 정한 세부)
- 반영 후: 헌법 갱신 불필요. 재실행 불필요

## docflow 수정 필요
- 위치: 같은 표, "Ubuntu–Windows 통신" 행 정의 위치
- 현재: "확정 · [통신 계약](../specs/003-windows-integration/contracts/protocol.md), [공유 코드](../core/motionlab_protocol/)"
- 제안: 끝에 "; 프로토콜 2 확장(5단계) [catalog-protocol.md](../specs/005-benchmark-case-generation/contracts/catalog-protocol.md)" 추가. 확정 내용: `PROTOCOL_VERSION = 2`, `welcome.catalog.benchmark = {types:[{order,type_id,title,case_keys}], show_review}`, `scene`의 선택 필드 `case`·`appearance`(RGBA), E01 비교 필드 제거, 프로토콜 1 클라이언트는 `PROTOCOL_MISMATCH`로 거절
- 이유: 통신 계약 버전이 바뀜(양쪽이 함께 따라야 함)
- 분류: 2
- DEC 필요: 아니오(plan Complexity Tracking에 근거)
- 반영 후: 재실행 불필요

## docflow 수정 필요
- 위치: 같은 표, "재생 입력과 결과" 행 정의 위치
- 현재: 데이터 모델·코드 계약·경로 파일 형식(002)
- 제안: "; 경로 출처 `benchmark_generated` 확장(5단계) [catalog-format.md §참조 경로](../specs/005-benchmark-case-generation/contracts/catalog-format.md)" 추가. 확정 내용: `source_case`는 `<type_id>/<case_id>`, `trace_ref`는 `#<type>/<case>` 또는 경로 안 연속한 두 폴더가 사례와 같아야 함, 승인 대기 허용(`benchmark_candidate`와 같은 규칙)
- 이유: 공통 경로 계약의 출처 값이 늘어남
- 분류: 2
- DEC 필요: 아니오
- 반영 후: 재실행 불필요

## docflow 수정 필요
- 위치: `docs/architecture.md §데이터·제어 흐름` 둘째 문단
- 현재: "Windows는 Core가 제공한 목록과 상태로 유형·사례를 선택하고 기존 재생 기능을 조작한다."
- 제안: 문장 뒤에 "목록·사례 정보는 통신 프로토콜 2의 `welcome.catalog.benchmark`와 `scene.case`로 전달된다." 추가(선택)
- 이유: 흐름 설명과 실제 통신 수단 연결
- 분류: 2
- DEC 필요: 아니오
- 반영 후: 재실행 불필요

## docflow 수정 필요
- 위치: `docs/architecture.md §외부 의존성과 저장소 구조`
- 현재: "`core/`, `visualization/`, `benchmark/`, `third_party/menagerie/`가 각 책임의 상위 위치다." / "`experiment/`는 Core 최적화 등 독립 실험의 ..."
- 제안: "`benchmark/`는 공식 카탈로그(`catalog.yaml`, `review.yaml`, `types.yaml`과 그 옆 `scenes/`·`cases/`)와 과거 증거(`e01_v6/`, `motionlab_benchmark/`)를 둔다. 서비스 설정 `benchmark` 절은 `catalog`·`review`·`show_review`다." 추가. `experiment/benchmark-generation/`(제작 작업 폴더, 미추적)과 제작 도구 패키지 위치는 Phase 3 구현 뒤 함께 반영 권장
- 이유: 저장소 구성 변경
- 분류: 3
- DEC 필요: 아니오
- 반영 후: 재실행 불필요

## 2026-12-22 00:00 · Claude Code · 실행 C Phase 2 완료 (T005–T018)
- 상태: Phase 2 task 전부 `[X]`. 미커밋. Ubuntu 전체 1,578 통과·실패 0·skip 0(236 s). Windows 전체 30 통과(`validation/windows-foundation.md` 회차 5).
- 사실: Windows 첫 전체 실행에서 3 실패. 1건은 프로토콜 버전을 고정한 시험 자료(`win_display` protocol=2 → 1로 수정), 2건(`win_execution` 첫 사례 선택 중 앱 TIMEOUT, `win_connection` 별도 프로세스 종료 때 `bye` 미수신)은 이후 두 번 재현되지 않음. 원인 미확인으로 기록.
- 사실: 공유 설정 해시(`configs/collision/default.yaml`, `configs/validation/tolerances.yaml`) 변화 없음.
- 대기(기존): `tests/fixtures/paths/invalid_trace_ref_*.yaml` 갈래, Phase 6 전 확정.
- 다음: 커밋 승인 → 실행 C Phase 3. docflow Update는 위 T018 안내대로 사용자가 진행.

## 2026-12-21 23:30 · Claude Code · 실행 C Phase 3 (T019–T031)
- 상태: T019–T031 `[X]`, 미커밋(마지막 커밋 `1a9f3c9f5`). Ubuntu 전체 1,656 통과·실패 0·skip 0(271 s, Phase 2 대비 +78).
- 결정: 최소 여유 거리는 같은 장면의 두 번째 `CollisionChecker`(margin = 보고 상한)로 모든 쌍 거리를 한 번에 재서 고정 쌍 제외(판정엔 안 씀). RRT-Connect `range` 0.5 rad(기본 ≈5.8 rad는 edge당 표본 1,000개 이상). 승인 대기 경로는 Core 물리 판정이 `NOT_EVALUATED`라 같은 합격 규칙을 도구가 적용. 목표 끝점 충돌 code는 `INVALID_INPUT`, 시작은 `INVALID_START_STATE`. CLI 종료 코드 4(예기치 않은 오류) 추가. planner 자체 Timeout도 `TIMEOUT`(사유로 watchdog과 구분). 상태·edge 판정은 `gates.py`(OMPL 없음)로 분리, 모듈 `context.py`·`commands.py` 추가.
- 다음: 커밋 승인 → Phase 4(T032–T034).

## 2026-12-21 23:47 · Claude Code · 실행 C Phase 4 착수 전 확인
- 상태: 마지막 커밋 `45d9f5b59`(Phase 3), 작업 트리 깨끗. 체크리스트 52/52, 오래된 산출물은 Phase 2 판단 유지, Phase 4를 막는 대기 없음.
- 결정: `promote-review`·`record-approval`의 "사례 폴더"는 quickstart §3·§4대로 공식 자산 폴더 `benchmark/cases/<type>/<case>/`. 표시 정보는 후보 파일에서 읽으므로 `validate`가 `identity.candidate`(후보 파일 경로)를 함께 기록하고, `promote-review`는 그 해시가 `identity.candidate_sha256`과 같을 때만 쓴다.
- 대기: T033의 "시험 카탈로그 후보를 검토 목록에 올리고 `configs/service/review.yaml`로 T016 재실행"의 대상 목록(공식 `benchmark/review.yaml`에 시험 후보를 올릴지). 사용자에게 질문.
- 결정(위 대기의 답, 사용자 선택 "임시 위치 사용"): 공식 `benchmark/`는 건드리지 않는다. 시험 후보는 미추적 폴더 `experiment/benchmark-generation/review-trial/`(그 안의 `catalog.yaml`·`review.yaml`·`scenes/`·`cases/`)에 올리고, 그곳을 가리키는 설정으로 서비스를 띄워 Windows에서 확인한다. T016은 기존 시험 카탈로그로 그대로 다시 실행한다.

## 2026-12-22 00:01 · Claude Code · 실행 C Phase 4 (T032–T033), T034 사용자 확인 대기
- 상태: T032·T033 `[X]`, 미커밋(마지막 커밋 `45d9f5b59`). Ubuntu 전체 1,691 통과·실패 0·skip 0(273 s, Phase 3 대비 +35). Windows `win_benchmark.py` 7 통과(회차 6).
- 결정: `validate` 본체를 `measure_case`로 나눠 `revalidate-catalog`가 같은 계산을 임시 자산 위치에서 다시 돌린다(승인 전 참조 경로 = 승인 파일에서 `provenance.approval`만 뺀 것, 바이트까지 같음). `validate`는 승인된 사례와 목록에 올라 있는 사례를 덮어쓰지 않는다(수정 결정 뒤에는 다시 검증 가능). 이전 결정 기록은 `approval-<기록 시각>-<결정>.yaml`로 보존. 승격·결정 처리 중 확인이 하나라도 실패하면 참조 경로·목록·결정 기록을 모두 되돌린다. `revalidate-catalog` 결과는 `<runs>/revalidate-<UTC>/report.yaml`과 사례별 새 검증 기록. `record-approval`에 `--scope`(기본 "공식 Benchmark")·`--exception`(기구학 전용 승인에 필수) 추가.
- 대기: T034 사용자 실화면 확인(임시 검토 목록 `experiment/benchmark-generation/review-trial/service.yaml`로 Core 시작 → 두 후보 선택·두 모드 실행·전환·오류 표시). 확인 전 Phase 5 착수 금지.
- 다음: 사용자 확인 결과를 `validation/windows-foundation.md`에 원문·일시와 기록 → T034 `[X]` → Phase 4 커밋 제안.
- 결정(위 대기의 답, 2026-12-22 00:11): 사용자 원문 "T034 확인 완료: 1~4 모두 정상 작동". T034 `[X]`. (5) 오류 표시는 실화면 확인 밖이고 T016 자동 시험으로만 확인됨을 `validation/windows-foundation.md`에 적음. Phase 4 완료, 커밋 제안 단계.

## 2026-12-22 14:45 · Claude Code · 실행 C Phase 5 (T035), T036 사용자 결정 대기
- 상태: T035 `[X]`, 미커밋(마지막 커밋 `800ac2643`). `open-space` 후보 `short-move`(대표)·`long-move`·`large-pose-change`를 검토 목록에 등록. 전체 Ubuntu 시험 1,691 통과·실패 0·skip 0(279 s). `configs/service/review.yaml` 구성의 서비스에서 세 사례 × 두 경로 × 두 모드 12회 모두 `COMPLETED`(Ubuntu loopback, 실제 Windows 앱은 미실행).
- 결정: 큰 자세 변화의 목표 공구 방향은 바깥쪽(q2+q3+q4 = -π). 0으로 두면 공구가 로봇 쪽을 향해 부자연스러움.
- 사실: 승인 전 `reference` 경로의 물리 실행은 앱에 `NOT_EVALUATED`로 나온다(Core 규칙). 도구 판정은 PASS이고 같은 경로인 `direct`는 앱에서도 `PASS`.
- 대기: T036 `open-space` 세 후보의 승인·수정·교체·제외 결정. 결정 기록 전 T037 착수 금지.
- 다음: 결정 원문·일시로 `record-approval` → 보고서 갱신 → T036 `[X]` → T037.

## 2026-12-22 15:01 · Claude Code · 실행 C Phase 5 (T036)
- 결정(위 대기의 답): 사용자 원문 "세 사례 모두 승인" → `open-space` 세 후보 approved, 공식 카탈로그 등록. `revalidate-catalog` 3건 MATCH. T036 `[X]`.
- 상태: 미커밋(유형 단위 커밋 제안, 답 대기).
- 다음: T037 `single-obstacle` 후보 설계.

## 2026-12-22 15:08 · Claude Code · 실행 C Phase 5 (T037), T038 사용자 결정 대기
- 상태: T037 `[X]`, 미커밋(마지막 커밋 `800ac2643`). `single-obstacle` 후보 `box-side-detour`(대표)·`cylinder-detour`·`box-overpass` 검토 목록 등록. Ubuntu 전체를 파일 기준 3묶음으로 동시에 실행: 1,690 통과·1 실패·skip 0. 실패는 `test_service_catalog.py`의 "공식 카탈로그가 비어 있음" 고정 기대(첫 승인으로 낡음)이며, 승인 사례와 정확히 같음 + 빈 카탈로그 시험 두 개로 나눈 뒤 그 파일과 관련 시험 41개 통과(전체 재실행은 안 함). 서비스 loopback 12회: `reference` 완주, `direct`는 기구학 `INVALID`·물리 `FORBIDDEN_CONTACT` 정지(의도대로). 실제 Windows 앱 미실행.
- 실패: 상자 높이 0.6 m(경로가 위로 넘어감), 상자 위치·끝점 변형 여러 개(목표를 지나쳤다 돌아오는 큰 우회)는 채택하지 않음. seed·예산은 그대로 두고 장면·끝점만 바꿈.
- 대기: T038 `single-obstacle` 세 후보의 승인·수정·교체·제외 결정. 유형 단위 커밋 여부.
- 다음: 결정 기록 → T038 `[X]` → T039 `barrier`.

## 2026-12-22 15:16 · Claude Code · 실행 C Phase 5 (T038 1차 결정)
- 결정(위 대기의 답): `single-obstacle` 세 후보 모두 수정(revise). 상자·원기둥을 본체에 더 가깝게, 넘기 상자는 더 높게, 과하지 않게. 시작·끝점과 넘기 상자 가로세로는 유지(원문은 각 `approval.yaml`). 유형별 승인 뒤 로컬 커밋 허용("유형별 승인 후 커밋은 허용할게.").
- 다음: 수정 후보 재제작·재검증 → 다시 사용자 결정.

## 2026-12-22 15:27 · Claude Code · 실행 C Phase 5 (T038 수정안), 사용자 재결정 대기
- 상태: 마지막 커밋 `3dd21732f`(open-space). `single-obstacle` 수정안 3개 재검증 PASS·물리 PASS, 검토 목록 재등록, 미커밋. 끝점은 그대로. 상자 y 0.70→0.65 m, 원기둥 중심 거리 0.632→0.550 m, 넘기 상자 높이 0.30→0.38 m. Ubuntu 전체(3묶음 동시) 실패 0·skip 0, 서비스 loopback 12회 의도대로. 실제 Windows 앱 미실행.
- 사실: 끝점·가로세로·상자 위치를 고정하면 넘기 상자 높이 상한은 0.39 m다(0.40 m에서 목표 자세 forearm 여유 0.0155 m < 0.02 m).
- 실패: 상자 y 0.60 m 이하(크게 돌아감), 넘기 상자 0.35~0.39 m·상자 1~3 cm 이동·끝점 1 cm 이내 조정(모두 목표를 약 0.2 m 지나쳤다 돌아오는 같은 형태의 경로).
- 대기: T038 수정안 세 개의 결정. `box-overpass`의 목표 지나침을 그대로 둘지, 끝점을 옮겨 줄일지.
- 다음: 결정 기록 → 유형 커밋 → T039 `barrier`.

## 2026-12-22 15:41 · Claude Code · 실행 C Phase 5 (T038 2차 수정안), 사용자 재결정 대기
- 결정(위 대기의 답): 세 후보 다시 수정(revise). 옆 우회·넘기는 목표를 지나쳤다 돌아오지 않게, 원기둥은 손목이 과하게 꺾이지 않게. 물체 위치·크기와 끝점 변경 허용. 목표는 "매끄럽고 불필요한 동작없이 장애물을 우회"하는 모습(다음 유형 설계에도 적용).
- 상태: 2차 수정안 재검증 PASS·물리 PASS, 검토 목록 재등록, 미커밋. 세 경로 모두 경유점 1개, 베이스 관절 되돌아감 0°. Ubuntu 전체(4묶음 동시) 실패 0, 서비스 loopback 의도대로. 실제 Windows 앱 미실행.
- 결정: 후보 고르는 방법 — 배치·끝점을 몇 cm 범위에서 바꿔 seed 101 탐색 결과를 비교하고, 관절별 되돌아간 양(베이스·손목 가중)이 가장 작은 것을 고름. seed·예산·판정 기준은 그대로.
- 대기: T038 2차 수정안 세 개의 결정.
- 다음: 결정 기록 → 유형 커밋 → T039 `barrier`.

## 2026-12-22 15:46 · Claude Code · 실행 C Phase 5 (T038 완료)
- 결정(위 대기의 답): 사용자 원문 "세 사례 모두 승인." → `single-obstacle` 세 사례 approved. T038 `[X]`.
- 결정: 같은 메시지에서 이미 승인된 `open-space/large-pose-change`만 수정 요청(시작점을 바닥에 더 가깝게, 시작·도착을 더 멀리). `barrier`(T039)는 그 재승인 뒤 시작.

## 2026-12-22 15:51 · Claude Code · 실행 C Phase 5 (open-space/large-pose-change 수정), 사용자 재승인 대기
- 상태: 마지막 커밋 `16f7d43b4`(single-obstacle). `large-pose-change`를 공식 목록에서 빼고(revise) 시작 높이 0.35→0.10 m, 도착 0.60→0.85 m로 다시 제작, 검증·물리 PASS, 검토 목록 등록. 미커밋. `open-space`의 다른 두 사례는 그대로 승인 상태.
- 결정: `record-approval`이 승인된 사례의 수정·교체·제외도 처리하게 함(data-model §상태 전이의 카탈로그→되돌림이 구현에 빠져 있었음). 승인 기록은 `approval-<시각>-approved.yaml`로 보존. 다시 승인하려면 검토 목록을 거쳐야 함. 시험 4개 추가.
- 사실: Ubuntu 전체를 4묶음 동시에 돌려 1,695 통과·1 실패(`test_silent_connection_gives_way_to_another_app`, 0.6 s 제한 시간 시험). 부하 없이 10/10, 파일 전체 18/18 통과 → 동시 실행 부하 영향으로 판단. 이후 이 파일은 따로, 나머지는 3묶음까지만 동시 실행.
- 대기: `large-pose-change` 수정안 결정. 결정 전 T039 착수 금지.
- 다음: 승인 기록 → 커밋 → T039 `barrier`.

## 2026-12-22 16:00 · Claude Code · 실행 C Phase 5 (open-space/large-pose-change 2차 수정안), 사용자 재승인 대기
- 결정(위 대기의 답): 1차 수정안 반려(팔꿈치만 크게 움직여 긴 이동과 구분 안 됨). 큰 자세 변화의 기준은 여섯 관절이 모두 적절히 변하고 도착점에서 공구가 바라보는 방향이 달라지는 것.
- 상태: 여섯 관절 39~75° 변화, 공구가 아래 → 옆(수평) 90°, TCP 이동 0.58 m로 다시 제작. 검증·물리 PASS, 검토 목록 등록, 미커밋. Ubuntu 전체(3묶음 + 시간 측정 파일 별도) 실패 0. 실제 Windows 앱 미실행.
- 실패: 시작·도착 높이만 벌린 안(팔꿈치 98°, 베이스·어깨 거의 0°).
- 대기: `large-pose-change` 2차 수정안 결정. 결정 전 T039 착수 금지.
- 다음: 승인 기록 → 도구 수정과 함께 커밋 → T039 `barrier`.

## 2026-12-22 16:03 · Claude Code · 실행 C Phase 5 (open-space/large-pose-change 재승인)
- 결정(위 대기의 답): 사용자 원문 "승인. barrier로 넘어가줘" → approved, 공식 목록 재등록.
- 다음: T039 `barrier` 후보 설계.

## 2026-12-22 16:08 · Claude Code · 실행 C Phase 5 (T039), T040 사용자 결정 대기
- 상태: T039 `[X]`, 마지막 커밋 `8f6f57402`. `barrier` 후보 `around-edge`(대표)·`over-barrier`·`alternative-side` 검증·물리 PASS, 검토 목록 등록, 미커밋. 세 경로 모두 경유점 1개, 베이스 되돌아감 0°. Ubuntu 전체 실패 0, 서비스 loopback 의도대로. 실제 Windows 앱 미실행.
- 사실: `over-barrier` 최소 여유 0.0203 m로 기준 0.02 m에 가깝다.
- 실패: 벽 안쪽 → 바깥, 목표가 벽 끝에 가까운 배치(목표를 17~50° 지나침).
- 대기: T040 `barrier` 세 후보의 결정. 결정 전 T041 착수 금지.
- 다음: 결정 기록 → 유형 커밋 → T041 `cluttered-space`.

## 2026-12-22 16:21 · Claude Code · 실행 C Phase 5 (T040 1차 결정과 수정안), 사용자 재결정 대기
- 결정(위 대기의 답): `alternative-side` approved("완벽해. 이건 승인해줘."). `around-edge`는 출발·목표점이 벽에 가려 서로 안 보이게, `over-barrier`는 벽을 높이거나 끝점을 낮추게 수정(revise).
- 상태: 두 수정안 검증·물리 PASS, 검토 목록 재등록, 미커밋(마지막 커밋 `8f6f57402`). 가림 조건: 벽의 로봇 쪽 끝이 두 점보다 0.08 m 이상 안쪽. 두 장면은 베이스 둘레로 각각 35°, -60° 돌려 놓음(지나침 없는 경로를 얻기 위해).
- 사실: Ubuntu 전체 1,695 통과·1 실패(`test_responses_keep_the_received_order`, 연결 끊김). 단독 10/10, 파일 전체 33/33 통과 → 동시 실행 부하로 판단. 이후 서비스 통신 시험은 한 묶음으로 모으고 무거운 묶음은 2개만 동시 실행.
- 대기: `around-edge`, `over-barrier` 수정안 결정. 결정 전 T041 착수 금지.
- 다음: 결정 기록 → 유형 커밋 → T041 `cluttered-space`.

## 2026-12-22 16:24 · Claude Code · 실행 C Phase 5 (T040 완료)
- 결정(위 대기의 답): 사용자 원문 "둘 다 승인. cluttered-space로 넘어가줘" → `around-edge`·`over-barrier` approved. T040 `[X]`.
- 다음: T041 `cluttered-space` 후보 설계.

## 2026-12-22 16:34 · Claude Code · 실행 C Phase 5 (T041), T042 사용자 결정 대기
- 상태: T041 `[X]`, 마지막 커밋 `8a3878648`(`barrier`). `cluttered-space` 후보 `multi-obstacle-detour`(대표)·`clutter-to-clutter`·`different-route` 검증·물리 PASS, 검토 목록 등록, 미커밋. 세 경로 모두 베이스 되돌아감 0°. 실제 Windows 앱 미실행.
- 사실: 직접 연결이 부딪히는 물체는 각각 3/3, 2/4, 2/3개. `multi-obstacle-detour` 최소 여유 0.0205 m로 기준 0.02 m에 가깝다.
- 사실: Ubuntu 전체 1,695 통과·1 실패(`test_replay_pacing.py` `test_duration_follows_the_factor[PHYSICS-1.0]`, 0.504 s 기대·0.544 s 측정). 단독 8/8, 파일 전체 32/32 통과 → 동시 실행 부하로 판단. 이후 시간 측정 시험은 다른 묶음이 끝난 뒤 단독 실행.
- 대기: T042 `cluttered-space` 세 후보의 결정. 결정 전 T043 착수 금지.
- 다음: 결정 기록 → 유형 커밋 → T043 `tabletop`.

## 2026-12-22 18:49 · Claude Code · 실행 C Phase 5 (T042 1차 결정: 세 후보 교체), 새 후보 결정 대기
- 결정(위 대기의 답): `multi-obstacle-detour`·`clutter-to-clutter`·`different-route` 모두 replace. 이유: 한 번 들었다 내리면 끝나 Single Obstacle과 구별 안 됨, 한 덩어리처럼 보임, 장식용 물체. 새 후보는 2개만.
- 상태: 새 후보 `under-board-over-box`(대표)·`between-objects-around-post` 검증·물리 PASS, 검토 목록 등록, 미커밋(마지막 커밋 `8a3878648`). 최소 여유 0.0260 / 0.0267 m. 교체된 세 사례 파일은 결정 기록과 함께 남아 있고 목록에는 없음. 실제 Windows 앱 미실행.
- 사실(참고 배치): 공식 seed 101·202에서 A는 판 바깥으로 빠져 높게 넘었고, B는 기둥 옆에서 거의 당겨지지 않아 배치를 다시 찾음. 장면 방향과 물체 위치만 바꾸고 seed·판정 기준은 그대로.
- 사실(조건 2, 경유점 하나를 끝점 범위 ±60°에서 무작위로 1,200번): A 2번, B 0번.
- 사실(조건 3, 최종 경로의 경유점을 σ 20°로 흔든 150번 중 통과 수, 전부 있음 → 하나 뺌): A 9 → board 37·low_box 25·post 17. B 9 → can_s 23·box_g 17·box_s 15·post 12·can_g 11.
- 대기: T042 두 후보의 결정. 결정 전 T043 착수 금지.
- 다음: 결정 기록 → 유형 커밋 → T043 `tabletop`.

## 2026-12-22 18:59 · Claude Code · 실행 C Phase 5 (T042 완료)
- 결정(위 대기의 답): 사용자 원문 "모두 승인하고 다음 tabletop 제작 진행해줘." → `under-board-over-box`·`between-objects-around-post` approved. T042 `[X]`. Ubuntu 전체 1,696 통과(승인 전 자산 기준).
- 다음: T043 `tabletop` 후보 설계(기대 판정과 근거를 `direct` 전에 고정).

## 2026-12-22 19:24 · Claude Code · 실행 C Phase 5 (T043), T044 사용자 결정 대기
- 상태: T043 `[X]`, 마지막 커밋 `3c2ac6022`(`cluttered-space`). `tabletop` 후보 `below-to-above`·`object-detour`·`table-approach` 검증·물리 PASS, 검토 목록 등록, 미커밋. 기대 판정은 `direct` 실행 전에 고정(BLOCKED·BLOCKED·VALID)했고 실제 판정과 일치. 실제 Windows 앱 미실행.
- 변경: 유형 검토 보고에 기대 판정의 근거가 빠져 있어(spec FR-006) `review.py`의 `type-report`에 항목을 추가하고 시험을 보강.
- 사실: Ubuntu 전체 1,696 통과(보고서 수정 전), 수정 뒤 casegen 시험 재실행 통과. `below-to-above` 최소 여유 0.0225 m.
- 사실: `object-detour` 경유점 하나로 600번 중 8번 성공. 경유점을 흔든 150번 중 통과 13 → post 제거 26, box 제거 21.
- 실패: 병과 상자가 2 cm 간격인 배치는 한 덩어리로 보여 쓰지 않음(현재 10 cm).
- 대기: T044 세 후보의 결정. 결정 전 T045 착수 금지.
- 다음: 결정 기록 → 유형 커밋 → T045 `shelf`.

## 2026-12-22 19:46 · Claude Code · 실행 C Phase 5 (T044 진행 중), `table-approach` 재확인 대기
- 상태: `below-to-above`·`object-detour` approved 기록, 공식 카탈로그로 옮김. `table-approach`는 revise 기록 뒤 다시 만들어 검토 목록에 등록. T044 `[ ]`, 유형 전체 미커밋.
- 결정: 사용자 지시로 `table-approach`의 시작점을 작업대 왼쪽 옆 바닥 가까이로 옮김. 기대 판정은 VALID에서 BLOCKED로 바꾸고 `direct` 실행 전에 고정(시작이 상판보다 낮은 옆, 목표가 상판 위 물체 사이).
- 사실: 새 배치 검증·물리 PASS, 최소 여유 0.0245 m, seed 101에서 채택. 경유점 하나로 600번 중 52번 성공. 경유점을 흔든 150번 중 통과 29 → can 제거 45, table 제거 50, box 제거 35. 실제 Windows 앱 미실행.
- 실패: 작업대 옆 가운데·안쪽에서 시작하는 배치는 팔뚝·손목이 상판과 다리에 닿아 시작 자세가 성립하지 않아 앞 모서리 옆으로 정함.
- 대기: 새 `table-approach`의 결정. 결정 전 T045 착수 금지.
- 다음: 결정 기록 → 유형 커밋 → T045 `shelf`.

## 2026-12-22 19:51 · Claude Code · 실행 C Phase 5 (T044 완료, T045 시작)
- 상태: T044 `[X]`. `tabletop` 세 사례 approved, 공식 카탈로그 14개. 유형 커밋 후 T045 `shelf` 후보 제작 시작.
- 사실: `table-approach` 승인 뒤 `revalidate-catalog` 14개 MATCH, 카탈로그 관련 시험 39 통과. 직전 Ubuntu 전체 1,696 통과.
- 다음: T045 후보 3개 → T046에서 사용자 결정 대기.

## 2026-12-22 20:29 · Claude Code · 실행 C Phase 5 (T045), T046 사용자 결정 대기
- 상태: T045 `[X]`, 마지막 커밋 `dabc63510`(`tabletop`). `shelf` 후보 `outside-to-compartment`(대표)·`inter-level-move`·`retract-and-reach` 검증·물리 PASS, 검토 목록 등록, 미커밋. 기대 판정은 모두 BLOCKED로 `direct` 실행 전에 고정, 실제와 일치. 실제 Windows 앱 미실행.
- 사실: 최소 여유 0.0269 / 0.0246 / 0.0301 m, 모두 seed 101에서 채택(탐색 5.2 / 20.0 / 5.2 s). 경유점 하나 성공 4 / 11 / 0 (각 600번). 칸 안 끝점은 모두 앞면에서 9.5 cm 이상 안쪽.
- 사실: 부재 제거 시험(경유점을 흔든 150번 중 통과 수): outside 13 → side_left 제거 41, inter 23 → board_2 제거 95, reach 11 → divider_1 제거 55. inter의 board_3, reach의 기둥, outside의 side_right는 영향 없음(선반 모양 유지용).
- 결정: 뒤판은 팔을 가려 빼고 앞뒤가 열린 선반으로 함. outside의 맨 위 칸은 경로에 영향이 없어 뺌.
- 실패: `retract-and-reach` 첫 배치는 목표가 칸 안 6 cm뿐이라 교체. 이미 목록에 있어 `validate`가 거부됐고(결정 기록 필요), 사용자 보고 전 미커밋 산출물이라 결정 기록을 만들지 않고 `shelf` 산출물 전체를 치운 뒤 세 사례를 처음부터 다시 제작함.
- 대기: T046 세 후보의 결정. 결정 전 T047 착수 금지.
- 다음: 결정 기록 → 유형 커밋 → T047 `narrow-passage`.

## 2026-12-22 20:52 · Claude Code · 실행 C Phase 5 (T046 진행 중), `shelf` 두 사례 재확인 대기
- 상태: `outside-to-compartment` approved, 공식 카탈로그 15개. `inter-level-move`·`retract-and-reach`는 revise 기록 뒤 다시 만들어 검토 목록에 등록. T046 `[ ]`, 유형 전체 미커밋.
- 결정: 사용자 지시로 두 사례의 선반을 로봇에 가까이 붙임. 베이스 중심에서 선반 앞면까지 inter 0.52 → 0.41 m, reach 0.60 → 0.39 m. 의도와 기대 판정(BLOCKED)은 그대로.
- 사실: 검증·물리 PASS, 최소 여유 0.0204 / 0.0202 m(기준 0.02 m), seed 101에서 채택. 경유점 하나 성공 2 / 0 (각 600번). 경유점을 흔든 150번 중 통과: inter 6 → board_2 제거 43, reach 6 → divider_1 제거 43. 실제 Windows 앱 미실행.
- 실패: Ubuntu 전체 1,695 통과·1 실패(`test_silent_connection_gives_way_to_another_app`, 다른 앱에 자리를 넘겨야 할 때 BUSY 거부). 단독 반복에서도 8번 중 1번 실패, 이어서 30번과 파일 전체 18개는 통과. **앞서 "동시 실행 부하 영향"으로 적은 판단은 맞지 않음(부하 없이도 실패). 원인 미확인.** 004 progress에도 원인 미확인 간헐 실패로 있음. 서비스 코드와 이 시험은 이번 단계에서 바꾸지 않았고, 시험은 Benchmark 자산을 읽지 않음.
- 대기: 두 사례의 결정(결정 전 T047 착수 금지). 위 간헐 실패를 따로 조사할지 여부.
- 다음: 결정 기록 → 유형 커밋 → T047 `narrow-passage`.

## 2026-12-22 20:58 · Claude Code · 실행 C Phase 5 (T046 완료, T047 시작)
- 상태: T046 `[X]`. `shelf` 세 사례 approved, 공식 카탈로그 17개. 유형 커밋 후 T047 `narrow-passage` 후보 제작 시작.
- 사실: 승인 뒤 `revalidate-catalog` 17개 MATCH, 카탈로그 관련 시험 통과.
- 다음: T047 후보 3개(통로 치수·양옆 여유 기록) → T048에서 사용자 결정 대기.

## 2026-12-22 21:25 · Claude Code · 실행 C Phase 5 (T047), T048 사용자 결정 대기
- 상태: T047 `[X]`, 마지막 커밋 `c8931d6bd`(`shelf`). `narrow-passage` 후보 `through-passage`(대표)·`enter-passage`·`directional-passage` 검증·물리 PASS, 검토 목록 등록, 미커밋. 기대 판정은 모두 BLOCKED로 `direct` 실행 전에 고정, 실제와 일치. 실제 Windows 앱 미실행.
- 변경: 통로 치수·링크 여유 기록 추가(`passage.py`, 후보 파일 `passage` 항목은 `narrow-passage`에서 필수, `validation.yaml` `clearance.passage`, 보고서 절, 재검증 대조). 판정 기준·Core는 바꾸지 않음. 단위 시험 파일 1개와 통합 시험 1개 추가, data-model·casegen-cli 계약 갱신.
- 사실: 통로 폭 0.309 / 0.328 / 0.299 m, 최소 여유 0.0248 / 0.0254 / 0.0228 m, 모두 seed 101에서 채택. directional의 최소 여유는 손목 링크끼리의 거리이고 벽까지는 0.0233 m. 경유점 하나 성공 1 / 1 / 0 (각 600번).
- 사실: 부재 제거 시험(경유점을 흔든 150번 중 통과 수): through 2 → wall_left 제거 23, enter 7 → wall_left 24·roof 22·wall_right 18, directional 6 → wall_left 57·wall_right 22.
- 실패: directional 첫 배치는 벽 위를 넘어 들어가 제외. enter 첫 배치는 바닥판 때문에 선반과 비슷해 보여 바닥판을 뺌.
- 대기: T048 세 후보의 결정(결정 전 T049 착수 금지). `test_silent_connection_gives_way_to_another_app` 간헐 실패 조사 여부(이번 전체 시험에서는 통과).
- 다음: 결정 기록 → 유형 커밋 → T049 `container`.

## 2026-12-22 21:49 · Claude Code · 실행 C Phase 5 (T048 완료, T049 시작)
- 상태: T048 `[X]`. `narrow-passage` 세 사례 approved, 공식 카탈로그 20개. 유형 커밋 후 T049 `container` 후보 제작 시작.
- 사실: 승인 뒤 `revalidate-catalog` 20개 MATCH, 관련 시험 54 통과. 직전 Ubuntu 전체 1,712 통과.
- 다음: T049 후보 3개 → T050에서 사용자 결정 대기.

## 2026-12-22 22:12 · Claude Code · 실행 C Phase 5 (T049), T050 사용자 결정 대기
- 상태: T049 `[X]`, 마지막 커밋 `b017fd3d9`(`narrow-passage`). `container` 후보 `outside-to-inside`(대표)·`inside-to-outside`·`different-approach` 검증·물리 PASS, 검토 목록 등록, 미커밋. 기대 판정은 모두 BLOCKED로 `direct` 실행 전에 고정, 실제와 일치. 실제 Windows 앱 미실행.
- 사실: 세 사례 모두 TCP 한 끝점은 용기 안, 다른 끝점은 밖. 최소 여유 0.0222 / 0.0283 / 0.0204 m, 모두 seed 101에서 채택. 경유점 하나 성공 13 / 35 / 0 (각 600번).
- 사실: 부재 제거 시험(경유점을 흔든 150번 중 통과 수): outside 15 → wall_left 56·wall_far 41, inside 23 → wall_right 64, different 7 → panel_top 29. 나머지 벽과 바닥은 영향이 작거나 없지만 용기 모양에 필요해 유지.
- 실패: 낮은 용기(높이 약 0.2 m) 배치와 먼 쪽 벽을 넘어 나가는 inside-to-outside 첫 배치(경유점 하나 93/600)는 너무 쉬워 정식 제작 전에 제외.
- 대기: T050 세 후보의 결정(결정 전 T051 착수 금지). `test_silent_connection_gives_way_to_another_app` 간헐 실패 조사 여부.
- 다음: 결정 기록 → 유형 커밋 → T051 `self-collision`.

## 2026-12-22 22:27 · Claude Code · 실행 C Phase 5 (T050 완료, T051 시작)
- 상태: T050 `[X]`. `container` 세 사례 approved, 공식 카탈로그 23개. 유형 커밋 후 T051 `self-collision` 후보 제작 시작.
- 다음: T051 후보 3개 → T052에서 사용자 결정 대기.

## 2026-12-22 22:57 · Claude Code · 실행 C Phase 5 (T051), T052 사용자 결정 대기
- 상태: T051 `[X]`, 마지막 커밋 `a8fb2283f`(`container`). `self-collision` 후보 `fold-to-unfold`(대표)·`posture-transition`·`different-link-interaction` 검증·물리 PASS, 검토 목록 등록, 미커밋. 장애물 없는 장면, 기대 판정은 모두 BLOCKED(self)로 `direct` 실행 전에 고정, 실제와 일치. 실제 Windows 앱 미실행.
- 사실: 직접 연결에서 부딪히는 링크는 fold·posture가 아래팔–손목3, different-link가 위팔–손목2·3. 최소 여유 0.0200 / 0.0200 / 0.0223 m(앞 두 개는 손목1–손목3 사이). 모두 seed 101에서 채택. 경유점 하나 성공 30 / 20 / 108 (각 600번).
- 사실: 자기 충돌은 접힌 자세나 손목이 뒤집히는 경우에만 드물게 생김(무작위 3,260쌍 중 26쌍).
- 시험: Ubuntu 전체 1,712개 중 1,711 통과·1 실패(`test_service_server.py::test_responses_keep_the_received_order`). 실패한 묶음 172개 재실행 결과는 84 passed + 88 passed.
- 원인: 위 시험의 클라이언트가 명령을 보낸 뒤 아무 바이트도 보내지 않아, 부하로 처리가 2초(`timeout_s`)를 넘으면 서버가 `TIMEOUT`으로 끊음. 5개 동시 실행 40번 중 1번 재현하고 서버 기록으로 확인. 서비스 코드·시험은 바꾸지 않음.
- 대기: T052 세 후보의 결정(결정 전 T053 착수 금지). 위 시험 보완 여부, `test_silent_connection_gives_way_to_another_app` 간헐 실패 조사 여부.
- 다음: 결정 기록 → 유형 커밋 → T053 `ground`.

## 2026-12-22 23:10 · Claude Code · 실행 C Phase 5 (T052 완료, T053 시작)
- 상태: T052 `[X]`. `self-collision` 세 사례 approved, 공식 카탈로그 26개. 유형 커밋 후 T053 `ground` 후보 제작 시작.
- 다음: T053 후보 3개 → T054에서 사용자 결정 대기.

## 2026-12-22 23:31 · Claude Code · 실행 C Phase 5 (T053), T054 사용자 결정 대기
- 상태: T053 `[X]`, 마지막 커밋 `27243efd5`(`self-collision`). `ground` 후보 `low-to-high`(대표)·`ground-avoidance`·`low-reach-transition` 검증·물리 PASS, 검토 목록 등록, 미커밋. 장애물 없는 장면, 기대 판정은 모두 BLOCKED(floor)로 `direct` 실행 전에 고정, 실제와 일치. 실제 Windows 앱 미실행.
- 사실: 직접 연결에서 손목2·손목3이 바닥에 닿음. 최소 여유 0.0204 / 0.0292 / 0.0234 m, 모두 seed 101에서 채택. 경유점 하나 성공 22 / 219 / 217 (각 600번): 뒤 두 사례는 손만 들면 풀려 쉬운 편.
- 시험: Ubuntu 전체 1,712 통과. 공식 사례 26개 `revalidate-catalog` MATCH(두 차례). 첫 시도는 118초 제한에 걸려 끝나지 않아 제한을 늘려 다시 실행함.
- 대기: T054 세 후보의 결정. `test_responses_keep_the_received_order` 시험 보완 여부, `test_silent_connection_gives_way_to_another_app` 간헐 실패 조사 여부, Phase 6 전에 확정할 `tests/fixtures/paths/invalid_trace_ref_*.yaml` 갈래.
- 다음: 결정 기록 → 유형 커밋 → Phase 5 완료 보고. Phase 6은 사용자가 요청할 때 시작.

## 2026-12-22 23:46 · Claude Code · 실행 C Phase 5 (T054 진행 중)
- 상태: `low-to-high`·`ground-avoidance` approved, 공식 카탈로그 28개. `low-reach-transition`은 revise 기록 뒤 다시 만들어 검토 목록에 등록. T054 `[ ]`, `ground` 유형 전체 미커밋.
- 원인: 수정 전 경로는 손이 0.368 m까지 올랐다가 목표 0.119 m로 내려옴(약 0.25 m 솟음). 동작을 크게 보이려고 탐색에서 높이 드는 경로를 우대한 것이 원인.
- 변경: 시작·목표 자세만 바꿈(탐색 조건·판정 기준 그대로). 새 경로는 손 높이 0.037~0.106 m로 목표보다 위로 올라가지 않음. 우회량 0.032 m(이전 0.477 m), 최소 여유 0.0234 m, seed 101, 총시간 6.76 s. 경유점 하나 성공 232/600으로 여전히 쉬운 편.
- 시험: Ubuntu 전체 1,712 통과, 공식 사례 28개 `revalidate-catalog` MATCH. 실제 Windows 앱 미실행.
- 대기: 수정한 `low-reach-transition`의 결정.
- 다음: 결정 기록 → 유형 커밋 → Phase 5 완료 보고.

## 2026-12-22 23:52 · Claude Code · 실행 C Phase 5 완료 (T054 완료)
- 상태: T054 `[X]`, Phase 5(T035–T054) 완료. `ground` 세 사례 approved, 공식 카탈로그 29개(10개 유형, `cluttered-space` 2개·나머지 3개씩). Phase 6 미착수.
- 사실: 승인 뒤 `revalidate-catalog` 29개 MATCH, 카탈로그 관련 시험 39 통과. 직전 Ubuntu 전체 1,712 통과. Windows 시험과 앱은 에이전트가 실행하지 않음.
- 대기(Phase 6 전 확정): `tests/fixtures/paths/invalid_trace_ref_*.yaml` 갈래. 추천: 활성으로 보고 새 출처 표기로 교체.
- 대기: `test_responses_keep_the_received_order` 시험 보완 여부(원인 확인됨), `test_silent_connection_gives_way_to_another_app` 간헐 실패 조사 여부(원인 미확인).
- 다음: 사용자가 요청하면 실행 C Phase 6(T055–T060).

## 2026-12-22 23:55 · Claude Code · Phase 6 전 결정 반영 (Phase 6 미착수)
- 결정(사용자): `tests/fixtures/paths/invalid_trace_ref_*.yaml`은 활성으로 보고 새 출처 표기로 교체. "다만 아직 phase 6은 실행하지마."
- 변경: 두 fixture 교체, research R13 표와 `validation/e01-inventory.md`에 결정·처리 결과 기록. 시험 코드와 Core는 바꾸지 않음. T055–T060은 모두 `[ ]`.
- 시험: 경로 형식·출처 시험 111 통과. Ubuntu 전체 1,712 중 1,711 통과·1 실패(`test_silent_connection_gives_way_to_another_app`, 새 앱이 `BUSY`로 거부됨). 교체한 fixture를 쓰지 않는 시험이고 전에도 간헐 실패함. 해당 묶음 18개 재실행 통과, 단독 12회 반복 모두 통과. 원인 미확인.
- 대기: `test_responses_keep_the_received_order` 시험 보완 여부, `test_silent_connection_gives_way_to_another_app` 간헐 실패 조사 여부.
- 다음: 사용자가 요청하면 실행 C Phase 6(T055–T060).

## 2026-12-23 00:39 · Claude Code · 간헐 실패 시험 보완 (Phase 6 미착수)
- 원인: `test_silent_connection_gives_way_to_another_app`은 시험 도우미 `until()`이 마지막에 보낸 `ping`을 서버가 늦게 읽으면, 새 앱 접속 뒤 온 신호로 세어 `BUSY`로 거부됨. 서버는 003 `contracts/protocol.md` 규칙대로 동작했으므로 시험 문제.
- 변경: `tests/integration/test_service_disconnect.py`에 `go_silent()` 추가(서버가 보낸 바이트를 모두 읽은 뒤 침묵 시작). 서비스 코드 변경 없음.
- 시험: 연결된 앱의 읽기만 0.05초 늦춘 조건에서 수정 전 5/5 실패, 수정 뒤 5/5 통과. Ubuntu 전체 1,712 통과.
- 대기: `test_responses_keep_the_received_order` 시험 보완 여부(원인 확인됨).
- 다음: 사용자가 요청하면 실행 C Phase 6(T055–T060).

## 2026-12-23 00:45 · Claude Code · 두 번째 간헐 실패 시험 보완 (Phase 6 미착수)
- 원인: `test_responses_keep_the_received_order`는 명령 30개를 보낸 뒤 아무것도 보내지 않아, 응답을 다 받는 데 `timeout_s`(2초)를 넘으면 서버가 `TIMEOUT`으로 끊음. 시험 문제.
- 변경: `tests/integration/test_service_server.py`에서 메시지를 받을 때마다 `ping`을 보냄. 서비스 코드 변경 없음.
- 시험: 서버 송신을 0.1·0.2초씩 늦춘 조건에서 수정 전 4/4 실패, 수정 뒤 4/4 통과(0.05초는 전후 모두 통과). Ubuntu 전체 1,712 통과.
- 대기: 없음.
- 다음: 사용자가 요청하면 실행 C Phase 6(T055–T060).

## 2026-12-31 17:26 · Claude Code · 실행 C Phase 6 완료 (T055–T060)
- 상태: T055–T060 `[X]`, 마지막 커밋 `6e6a6a746`, Phase 6 변경 전부 미커밋. Core·서비스·Viewer 코드와 판정 기준 변경 없음. Phase 7 미착수.
- 결정: 재생 최소 거리는 승인 값 대신 같은 표본인 `checks.core.min_distance_m`과 완전 일치로 비교. 공식 유형에 없는 `base` 충돌은 독립 fixture로 유지. T001에 없던 보존 파일 해시는 착수 커밋에서 만들어 보충(근거: `validation/e01-inventory.md` §6, `preflight.md`).
- 시험: Ubuntu 전체 1,833 통과·실패 0·skip 0(3묶음 동시 + `test_replay_pacing.py` 단독). 공식 사례 29개 MATCH. Windows는 `win_execution.py` 5개만 실행해 통과.
- 대기: 없음.
- 다음: 커밋 → 사용자가 요청하면 실행 C Phase 7(T061–T064).

## 2026-12-31 17:54 · Claude Code · 실행 C Phase 7 (T061·T062·T064 완료, T063 사용자 확인 대기)
- 상태: 마지막 커밋 `dff11f87d`. T061·T062·T064 `[X]`, T063은 확인 목록만 만들고 `[ ]`. 미커밋은 이 Phase의 기록 문서와 `pytest-final` 요약뿐이며 코드·설정·시험·자산 변경 없음.
- 결정: 재현 확인은 CLI 전체 실행 두 번의 기록이 `git_dirty: true`(시험 부산물 파일)라, 부산물을 치우고 같은 함수를 3묶음으로 나눠 깨끗한 트리에서 한 번 더 실행함.
- 대기: `validation/windows-checklist.md` A1–A10, B1–B5, C1–C2의 사용자 실화면 확인. 확인 전 Phase 8의 완료 보고(T066) 착수 금지.
- 다음: 사용자 답을 원문·일시로 기록 → T063 `[X]` → 커밋 → 실행 C Phase 8(T065–T067).

## 2026-12-31 18:30 · Claude Code · 실행 C Phase 7 (T063 재확인 대기)
- 상태: 사용자가 A1–C2 모두 성공으로 답함. Core 실행 기록 54건과 대조하니 A10(`ground` 3개)과 B3(일시정지·재개·정지)의 기록이 없어 T063은 `[ ]`로 둠. 나머지는 성공으로 기록. Phase 7 전체 미커밋.
- 결정(사용자): T063 결과까지 넣어 한 번에 커밋.
- 대기: A10, B3 재확인. 답을 받으면 기록하고 커밋.
- 다음: 재확인 기록 → T063 `[X]` → 커밋 → 실행 C Phase 8(T065–T067).

## 2026-12-31 18:34 · Claude Code · 실행 C Phase 7 완료 (T061–T064)
- 상태: T063 `[X]`. 사용자가 A10·B3을 재확인해 성공으로 답했고 실행 기록 7건과 맞음. Phase 7 전체를 한 번에 커밋(사용자 승인).
- 대기: 없음.
- 다음: 사용자가 요청하면 실행 C Phase 8(T065–T067).

## 2026-12-31 18:37 · Claude Code · 실행 C Phase 8 완료 (T065–T067)
- 상태: T065–T067 `[X]`, 67개 task 모두 완료. 마지막 커밋 `cfd88ee52`, Phase 8은 문서만 바꿨고 미커밋. 완료 보고의 최종 판정은 `PASS`.
- 결정: quickstart §3·§4에 현재 상태 설명을 더함(승인된 예시 사례는 `validate`가 거부, 검토 목록은 비어 있음). 절차와 기준은 그대로.
- 대기: 없음.
- 다음: 커밋 → converge → 아래 안내로 docflow Update(사용자).

### T067 docflow 반영 안내 (impact.md 형식)

`docs/`는 2026-12-21 이후 바뀌지 않아 T018 안내도 아직 반영되지 않았다. 아래가 T018 내용까지 합친 최종안이므로 이것만 반영하면 된다.
모두 DEC는 필요 없고, 반영 뒤 헌법 갱신이나 단계 재실행도 필요 없다.

## docflow 수정 필요
- 위치: `docs/roadmap.md §단계` 5단계 행, 진행 상태 열
- 현재: "착수 전"
- 제안: "완료". 문서 머리의 근거에 "[5단계 완료 보고](../specs/005-benchmark-case-generation/validation/completion-report.md)" 추가
- 이유: B01–B09 관문을 모두 통과함
- 분류: 3

## docflow 수정 필요
- 위치: `docs/roadmap.md §의존성과 위험`의 "5단계 제작 및 승인"·"E01 교체", `§미결정`
- 현재: 앞으로 할 일로 적혀 있음("전환 범위를 5단계 설계에서 확인한다", "유형별 제작·검증에서 확정한다")
- 제안: 결과로 바꿈. 10개 유형 29개 사례 승인, 활성 E01 참조 0건, `benchmark/e01_v6/`와 `benchmark/motionlab_benchmark/`는 과거 증거로 보존. `§미결정`에서는 5단계 문장 삭제
- 이유: 두 항목 모두 끝남
- 분류: 3

## docflow 수정 필요
- 위치: `docs/architecture.md §위험과 미결정`의 첫 문단과 공유 계약 표 "공식 Benchmark 카탈로그 및 선택·로드" 행
- 현재: "1~4단계 공유 계약은 확정이다. 5단계의 … 세부 정의는 해당 기능 설계에서 확정한다." / "세부 미결정 · 5단계 기능 설계에서 정의"
- 제안: 첫 문단은 "1~5단계 공유 계약은 확정이다." 표는 "확정 · [카탈로그 형식](../specs/005-benchmark-case-generation/contracts/catalog-format.md), [통신·화면](../specs/005-benchmark-case-generation/contracts/catalog-protocol.md), [데이터 모델](../specs/005-benchmark-case-generation/data-model.md), [코드](../core/motionlab_core/benchmark_catalog.py)"
- 이유: 형식·로더·서비스·화면이 구현됐고 회귀 시험과 사용자 확인을 통과함
- 분류: 2

## docflow 수정 필요
- 위치: 같은 표의 "Ubuntu–Windows 통신"·"재생 입력과 결과" 행, 정의 위치
- 현재: 3단계와 2단계 계약만 가리킴
- 제안: 통신 행에 "프로토콜 2 확장(5단계) [catalog-protocol.md](../specs/005-benchmark-case-generation/contracts/catalog-protocol.md)", 재생 행에 "경로 출처 `benchmark_generated`(5단계) [catalog-format.md](../specs/005-benchmark-case-generation/contracts/catalog-format.md)" 추가
- 이유: 두 계약이 5단계에서 확장됨. `specs/002`·`003` 문서는 고치지 않았음
- 분류: 2

## docflow 수정 필요
- 위치: `docs/architecture.md §외부 의존성과 저장소 구조`
- 현재: `benchmark/`는 상위 위치로만, `experiment/`는 독립 실험 보관 위치로만 적혀 있음. OMPL은 "실행 확인은 5단계에서 수행한다"
- 제안: 다음 세 가지를 반영
  - "`benchmark/`에는 공식 자산(`catalog.yaml`, `review.yaml`, `types.yaml`, `scenes/`, `cases/`, `validation/`), 오프라인 제작 도구 `motionlab_casegen/`, 과거 증거(`e01_v6/`, `motionlab_benchmark/`)가 있다."
  - "사례 제작의 후보와 탐색 기록은 `experiment/benchmark-generation/`에 두며 Git이 추적하지 않는다."
  - OMPL 문장은 "5단계에서 실행을 확인했다([착수 전 확인](../specs/005-benchmark-case-generation/validation/preflight.md))"로 바꿈
- 이유: 저장소 구성이 바뀌었고 OMPL 확인이 끝남
- 분류: 3

## docflow 수정 필요
- 위치: `docs/requirements.md §미결정`
- 현재: "5단계 사례별 구체 수치·장면·경로 및 검증 절차는 해당 기능 설계와 제작·승인 과정에서 확정한다. 정량 수용 기준은 1~4단계 모두 확정이다."
- 제안: "정량 수용 기준은 1~5단계 모두 확정이다."로 줄이고 [5단계 기준](../specs/005-benchmark-case-generation/spec.md)(§Success Criteria) 링크 추가
- 이유: 5단계 사례와 기준이 확정됨
- 분류: 1

## 2026-12-31 18:46 · Claude Code · converge (T068, T069 추가)
- 상태: 마지막 커밋 `9f7eeba92`. `tasks.md`에 Phase 9(T068, T069)를 더했고 미커밋. 구현은 하지 않음. 코드·자산에서 요구와 어긋난 것은 찾지 못했고 두 건 모두 문서 문제.
- 시험: 기능 관련 Ubuntu 시험 495개 통과. 전체 Ubuntu·Windows 시험은 다시 실행하지 않음(`dff11f87d` 이후 코드·자산 변경 없음).
- 대기: T069 처리 방식. 추천: 문서를 실제 방식에 맞춤. 대안: 제작 도구에 `<run-id>` 폴더를 넣음(이미 덮어쓴 기록은 되살릴 수 없음).
- 다음: 커밋 → 실행 C: phase 9 → converge 재확인.

## 2026-12-31 18:52 · Claude Code · 실행 C Phase 9 완료 (T068, T069)
- 상태: T068·T069 `[X]`, 69개 task 모두 완료. 마지막 커밋 `585788250`, Phase 9는 문서만 바꿨고 미커밋.
- 결정(사용자): T069는 A안(문서를 실제 저장 방식에 맞춤). 제작 도구는 바꾸지 않음.
- 결정: quickstart §2에 빠져 있던 `test_runtime_without_ompl.py`를 더하고, 완료 보고의 SC-009 근거 시험 이름을 바로잡음.
- 시험: quickstart §2의 기존 명령 209개 통과, 뒤에 더한 `test_runtime_without_ompl.py`는 따로 실행해 통과.
- 대기: 없음.
- 다음: 커밋 → converge 재확인 → docflow Update(T067 안내, 사용자).

## 2026-12-31 18:56 · Claude Code · converge 재실행 (수렴)
- 상태: 추가할 task 없음, `tasks.md` 변경 없음(69개 모두 `[X]`). 마지막 커밋 `57ceb8f93`, 이 기록만 미커밋.
- 시험: 기능 관련 Ubuntu 시험 495개 통과. 전체 Ubuntu·Windows 시험은 다시 실행하지 않음(`dff11f87d` 이후 `benchmark/README.md`와 기능 문서만 바뀜).
- 대기: 없음.
- 다음: 사용자가 T067 안내로 docflow Update → 브랜치를 `main`에 반영할지 결정.

## 2026-12-31 21:32 · Claude Code · E01 자산 제거 준비 (docflow·헌법·5단계 문서)
- 상태: docflow 반영 커밋 `ad5379132`(T067 안내와 DEC-006), 헌법 v2.0.0 커밋 `b0ac2e912`. 이 기능의 spec·plan·research·data-model·quickstart를 맞추고 `tasks.md`에 Phase 10(T070–T078)을 더함. 이 변경은 미커밋. E01 파일·코드·시험은 아직 그대로.
- 결정(사용자): E01 변환 자산과 전용 도구·시험은 현재 파일에서 제거하고 Git 이력으로 보관. 이전 단계 `specs/`·`kickoff/`와 Git 이력은 유지. T067 안내의 "과거 증거로 보존" 문구는 DEC-006으로 대체.
- 결정: `validation/e01-preserved.sha256`은 복원한 파일을 대조할 수 있게 남김. `tests/perf/`는 공식 사례 입력으로 바꿔 유지.
- 시험: 실행하지 않음(문서만 변경).
- 영향 분석: docflow(`ad5379132`)와 헌법(`b0ac2e912`) 변경을 이 기능 문서에 반영함.
- 대기: 없음.
- 다음: 커밋 → 사용자가 요청하면 실행 C Phase 10(T070–T078).

## 2026-12-31 21:56 · Claude Code · 실행 C Phase 10 (T070–T076 완료, T077 재확인 대기)
- 상태: T070–T076 `[X]`, 마지막 커밋 `0988696e1`, Phase 10 변경 전부 미커밋. E01 파일 78개 제거, 코드·설정·시험의 E01 언급 0건.
- 시험: Ubuntu 1,741개 통과(실패·skip 0), 공식 사례 29개 MATCH. Windows 30개 중 29개 통과, 1개는 다른 창이 화면을 가려 실패(`validation/regression.md` T077).
- 대기: 화면을 가리는 창을 최소화한 상태에서 `win_display.py` 재실행.
- 다음: 재실행 통과 → T077 `[X]` → T078 → 커밋 제안.

## 2026-12-31 22:25 · Claude Code · 실행 C Phase 10 완료 (T070–T078)
- 상태: T077·T078 `[X]`, 78개 task 모두 완료. 마지막 커밋 `0988696e1`, Phase 10 변경 전부 미커밋.
- 시험: `win_display.py` 재실행 5개 모두 통과(사용자가 화면을 비움). 나머지 결과는 앞 항목과 같음.
- 대기: 없음.
- 다음: 커밋 → 아래 docflow 반영 → `main` 병합 결정(사용자).

### T078 docflow 반영 안내 (impact.md 형식)

## docflow 수정 필요
- 위치: `docs/roadmap.md §의존성과 위험`의 "E01 자산 제거"
- 현재: "남은 변환 자산과 전용 도구·시험은 DEC-006에 따라 제거한다. 제거 뒤 Ubuntu·Windows 전체 회귀 시험을 통과해야 한다."
- 제안: 제목을 "E01 자산 제거 — 해소"로, 내용을 "공식 카탈로그와 활성 실행 참조를 교체하고 DEC-006에 따라 변환 자산과 전용 도구·시험을 제거했다. 제거 뒤 회귀 시험을 통과했다([5단계 완료 보고 §6](../specs/005-benchmark-case-generation/validation/completion-report.md))."로 바꿈
- 이유: 제거와 회귀 확인이 끝남
- 분류: 3

## 2026-12-31 23:03 · Claude Code · 프로젝트 폴더 정리
- 상태: 마지막 커밋 `adada882c`, 정리 변경은 미커밋. 로컬 E01 기록과 인용되지 않은 5단계 임시 기록 1,121개 폴더 삭제(`validation/e01-inventory.md` §8). 5단계 임시 기록은 `runs/service/` 403개, `runs/windows/` 2개, `runs/casegen/` 53개, `experiment/benchmark-generation/`의 `review-trial/`·`cluttered-space-redesign/`.
- 결정(사용자): E01은 과거 문서의 언급과 삭제 사실만 남긴다. 4단계 기록은 공식 사례로 다시 측정한 뒤 이전 결과와 함께 지운다. `e01-preserved.sha256`도 삭제(2026-12-31 앞 항목의 "남김" 결정을 대체).
- 대기: 없음.
- 다음: 커밋 → `main` 병합 결정(사용자).
