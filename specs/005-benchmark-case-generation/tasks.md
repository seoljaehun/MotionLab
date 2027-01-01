---
description: "Task list for benchmark-case-generation"
---

# Tasks: Benchmark 제작 및 실행 통합 (benchmark-case-generation)

**Input**: `specs/005-benchmark-case-generation/` 의 spec.md, plan.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: 포함한다. 헌법 III(시험 없는 기능은 완료 아님)과 spec FR-011·FR-022·FR-036·FR-037이 자동 시험을 요구한다.

**Organization**: Phase는 사용자 시나리오(US1–US5) 순서다. US3(유형별 제작)은 유형마다 **사용자 승인 멈춤점**이 있다.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 다른 파일이고 끝나지 않은 task에 기대지 않아 병렬 가능
- **[Story]**: US1–US5
- 명령은 quickstart.md의 `PY=/home/seolj/miniforge3/envs/motionlab/bin/python` 기준. Windows 명령은 PowerShell에서 `&`로 실행(`AGENTS.md`)

---

## Phase 1: Setup

- [X] T001 착수 전 확인을 `specs/005-benchmark-case-generation/validation/preflight.md`에 적는다: 현재 HEAD·브랜치, `git status`, Python·MuJoCo·NumPy·PyYAML·OMPL 버전(Ubuntu), Windows venv의 Python·MuJoCo·PySide 버전(PowerShell `&` import), `configs/collision/default.yaml`·`configs/validation/tolerances.yaml`·`configs/service/default.yaml`의 SHA-256
- [X] T002 착수 기준선으로 전체 Ubuntu 시험을 실행하고(`$PY -m pytest -rs --motionlab-record-dir=records/benchmark-case-generation/pytest`) 수집 수·통과 수·skip 목록과 사유를 `validation/preflight.md`에 적는다(spec SC-007 기준, research R1)
- [X] T003 E01 참조 조사 결과를 `specs/005-benchmark-case-generation/validation/e01-inventory.md`에 표로 만든다: 파일·줄, 갈래(활성 실행 참조·과거 증거·측정 재현 도구), 처리 방법, 처리 결과 칸(research R13, spec FR-034). `grep -rn "e01_v6\|E01\|motionlab_benchmark"`과 E01 사례 ID 접두어(`DEV-`, `EDGE-`, `NEAR-`, `INVALID-`) 검색을 모두 반영한다
- [X] T004 [P] 2026-12-21 사용자가 정한 수용 기준 두 개(research R14: 최소 여유 거리 0.02 m·예외 없음·좁은 공간은 양옆 여유를 0.02 m보다 크게 설계, 대표 회피 사례 범위)를 원문·일시와 함께 `validation/preflight.md`에 옮겨 적는다

---

## Phase 2: Foundational (모든 시나리오의 선행 조건)

**⚠️ 이 Phase가 끝나기 전에는 사례를 제작하지 않는다.** 공유 계약(카탈로그·선택·로드)을 여기서 확정한다(`docs/architecture.md §위험과 미결정`).

- [X] T005 [P] 경로 출처 확장 시험을 먼저 쓴다: `tests/unit/test_path_provenance_generated.py` — `kind: benchmark_generated` 정상 로드, `source_case: <type>/<case>`와 `trace_ref`의 사례 ID 일치·불일치(`INVALID_PATH`), 기존 kind·fixture 로드 불변(research R10)
- [X] T006 `core/motionlab_core/contracts.py`의 `ProvenanceKind`에 `BENCHMARK_GENERATED`를 더하고 `core/motionlab_core/paths.py`의 `trace_ref` 사례 ID 검사를 `<type>/<case>` 형식까지 넓혀 T005를 통과시킨다. 경로 형식 계약 갱신은 `specs/005-benchmark-case-generation/contracts/catalog-format.md` §참조 경로를 정본으로 하고 002 계약은 고치지 않는다
- [X] T007 [P] 카탈로그 시험 자산을 만든다: `tests/fixtures/benchmark-gen/catalogs/`에 정상(유형 2개, 사례 2·3개), 경계(검토 목록만, 공식 목록만), 오류(중복 `(type_id, case_id)`, 알 수 없는 유형, 누락 참조 파일, SHA-256 불일치, 장면 ID 불일치, 모델·정책·허용차 해시 불일치, 공식 목록의 `pending` 항목, 검토 목록의 `approved` 항목, 승인 기록 없음, 알 수 없는 키·중복 키, `benchmark/` 밖을 가리키는 참조(`experiment/` 상대 경로, 절대 경로, `..` 탈출, 밖을 가리키는 심볼릭 링크), 팔레트에 없는 `appearance` 이름, 장면에 없는 장애물 이름) 카탈로그와 그 장면·경로 파일(spec FR-021, FR-022, FR-024)
- [X] T008 [P] `tests/unit/test_benchmark_catalog.py`를 쓴다: T007 카탈로그마다 기대 결과(정상 항목, 오류 항목의 code·이유, 파일 전체 오류). `case_input()`이 `scene`·`start_q`·`goal_tcp_pose`·`constraints`만 갖고 참조 목표 q·경로·검증 기록 필드가 없음(spec FR-023). 반환 객체 읽기 전용·호출 간 독립(헌법 VII). `benchmark/` 밖 참조 거부(spec FR-024)
- [X] T009 [P] `tests/unit/test_benchmark_palette.py`를 쓴다: `benchmark/types.yaml` 팔레트 색이 모두 불투명이고, 로봇 재질 색(원본 MJCF에서 읽음)·참조 TCP 표식·목표 TCP 마커(`renderer.py` 상수)·결과 성공·실패 색(`panels.py` 상수)과 RGB 유클리드 거리 0.25 이상, 팔레트끼리 0.25 이상(spec FR-003, data-model §팔레트). 기대 경계값은 spec의 0.25이며 코드 상수에서 다시 계산한다
- [X] T010 `benchmark/types.yaml`(10개 유형과 팔레트, data-model §BenchmarkType·§팔레트)과 `core/motionlab_core/benchmark_catalog.py`(research R11, contracts/catalog-format.md)를 만들어 T008·T009을 통과시킨다(spec FR-021–FR-024). 목표 TCP 마커 색 상수는 T015에서 `renderer.py`에 두되 T009이 먼저 그 값을 기대하도록 data-model §팔레트 값을 쓴다
- [X] T011 [P] 서비스·통신 시험을 먼저 쓴다: `tests/integration/test_service_benchmark.py` — 새 `benchmark` 설정 절(`catalog`, `review`, `show_review`) 검증과 이전 키 거부(`INVALID_CONFIG`), `welcome.catalog.benchmark`의 유형·`case_keys` 순서와 `show_review` 켬/끔, `select_scene(case/...)` 뒤 `scene.case`·`appearance`·시작 상태 = `start_q`, 오류 사례 선택 거절 code, 실행 중 사례 변경 `INVALID_STATE`, `reference`·`direct` 경로 `start` 두 모드, 프로토콜 1 클라이언트 `reject(PROTOCOL_MISMATCH)`, 같은 `id`의 `select_scene` 재전송은 다시 적용하지 않고 보관한 응답을 다시 보냄, 빠르게 연달아 보낸 `select_scene` 두 개는 받은 순서대로 응답하고 두 번째 장면의 `scene` 뒤에는 첫 장면의 `snapshot`을 보내지 않음(contracts/catalog-protocol.md, spec FR-025–FR-028, FR-031)
- [X] T012 `core/motionlab_protocol/messages.py`를 프로토콜 2로 바꾸고(`welcome.catalog.benchmark`, `scene.case`, `scene.appearance` 필드 검증) `core/motionlab_core/service/config.py`·`catalog.py`·`session.py`에서 E01 사례 읽기(`_benchmark_entries`, `_revalidation`)를 새 카탈로그 모듈 사용으로 바꿔 T011과 기존 서비스 시험을 통과시킨다. 이전 `benchmark` 설정 키를 쓰는 `tests/unit/test_service_config.py`·`test_service_catalog.py`의 해당 시험은 같은 의도(정상 설정 수락, 잘못된 설정 거부, 카탈로그 항목·오류 표시)를 새 형식으로 바꾼다. E01 활성 참조 처리 결과를 `validation/e01-inventory.md`에 적는다
- [X] T013 [P] `configs/service/review.yaml`(검토용, `show_review: true`)을 만들고, 임시로 빈 `benchmark/catalog.yaml`·`benchmark/review.yaml`(형식 헤더만)을 둔다. `configs/service/default.yaml`의 `benchmark` 절을 새 형식으로 바꾼다(빈 카탈로그로도 서비스가 시작해야 함)
- [X] T014 [P] 의존 분리 시험을 넓힌다: `tests/unit/test_dependency_direction.py`에 `core/`, `core/motionlab_protocol/`, `visualization/`이 `ompl`·`motionlab_casegen`을 import하지 않음(ast), `tests/integration/test_runtime_without_ompl.py`에 `ompl` import를 막은 하위 프로세스에서 서비스 시작·시험 카탈로그 사례 로드·기구학 재생 성공(spec FR-011, SC-009, research R3)
- [X] T015 Viewer를 프로토콜 2에 맞춘다(프로토콜 1을 고정한 `tests/unit/test_viewer_connection.py`의 `welcome` 시험 자료도 2로 바꾼다): `visualization/motionlab_viewer/panels.py`(유형 선택, 사례 목록과 "승인 대기"·"기구학 전용"·오류 표시, 설명·의도·기대 직접 판정), `presenter.py`(E01 비교 상태 표시 제거, [시작 자세 보기]·[목표 자세 보기]가 `start_q`·`reference_goal_q` 사용, 실행 중 사례 변경 잠금, 마지막 요청 `key`와 다른 결과 무시), `renderer.py`(목표 TCP 마커, `appearance` 색). contracts/catalog-protocol.md §화면. 먼저 `tests/unit/test_viewer_presenter.py`에 시험을 더한다: 유형 변경 시 사례 목록·설명 비움, 실행 중 사례 변경 잠금, 연달아 고른 사례 A→B에서 늦게 온 A의 `scene`·응답이 선택 상태와 화면 값을 바꾸지 않음, 같은 사례 중복 선택 시 명령 하나만 보냄, 검토 후보·기구학 전용·오류 사례 표시 문구(spec FR-025–FR-030)
- [X] T016 Windows 시험 `tests/windows/win_benchmark.py`를 만들고 `tests/windows/run.py`에 넣는다: 시험 카탈로그로 유형·사례 선택, 로드된 장면·시작 상태·경로가 카탈로그와 일치, 두 모드 실행·일시정지·재개·정지·초기화, 사례 전환 시 이전 실행·목록 정리, 오류 사례(누락·잘못된 ID·해시 불일치·설정 불일치)의 표시와 실행 비활성, 통신 단절 표시, 목표 마커가 물리 형상을 추가하지 않음, 사례 A→B를 응답 전에 연달아 고를 때 화면이 B로 끝나고 A의 늦은 상태가 B 화면에 섞이지 않음, 같은 사례 버튼 연타 시 장면 전환 1회(spec SC-005, FR-027, FR-028)
- [X] T017 Windows에서 T016와 기존 Windows 시험 전체를 실행하고(quickstart §6 PowerShell) 결과를 `validation/windows-foundation.md`에 적는다. 실패하면 멈추고 보고한다
- [X] T018 docflow 반영 안내를 `progress.md`에 impact.md 형식으로 적는다: plan §이전 단계 계약 변경과 docflow 반영의 표 항목마다 실제 확정 내용·정의 위치·영향받는 docflow 절(`docs/architecture.md §위험과 미결정` 공유 계약 표의 5단계 행 상태 `확정`과 정의 위치, `§데이터·제어 흐름`의 프로토콜 2 언급, `§외부 의존성과 저장소 구조`의 `benchmark/` 구성). docflow 문서는 직접 고치지 않는다

**Checkpoint**: 공통 기반 완료 — 사례 제작 도구 구현 가능.

---

## Phase 3: User Story 1 — 사례 후보 제작·자동 검증 도구 (P1) 🎯 MVP

**Goal**: 해석 기준 장면에서 직접 연결·탐색·조밀 검증·기록이 기대대로 동작하는 headless 도구.

**Independent Test**: `tests/fixtures/benchmark-gen/` 장면만으로 quickstart §2 시험 통과. 공식 사례 불필요.

### Tests (먼저 작성, 실패 확인)

- [X] T019 [P] [US1] 해석 기준 장면·후보를 만든다: `tests/fixtures/benchmark-gen/scenes/`(빈 공간, 관절 1축 회전 경로를 가로막는 상자, 구간 검사 표본 사이에만 걸리는 얇은 판, 바닥 근접, self 위반 자세 쌍)과 `candidates/`. 각 장면의 기대 판정·위반 범주·첫 위반 t 범위를 형상 치수에서 손으로 구해 `tests/fixtures/benchmark-gen/README.md`에 근거와 함께 적는다(헌법 III)
- [X] T020 [P] [US1] `tests/unit/test_casegen_direct.py`: 후보 파일에 기대 판정이 없거나 직접 연결 실행 뒤 바뀌면 거부(spec FR-006), 끝점 유효성(비유한·한계 밖·충돌 → 기존 code), FK 목표 Pose가 공개 FK와 `fk` 허용차 안, 직접 연결 `VALID`·`BLOCKED`(범주·첫 위반 t)·`INCOMPLETE`·`ERROR` 분류, 의도 비교(`INTENT_MISMATCH`: 의도 범주 없음, 다른 범주가 섞임 — 조밀 표본 전 구간의 범주 집합으로 판정) (research R4)
- [X] T021 [P] [US1] `tests/unit/test_casegen_dense.py`: h = 정책 간격/2, 구간 분할 수 공식과 양 끝점 포함(간격이 h의 정수배·비정수배·0인 구간), 얇은 판 장면에서 Core 구간 검사는 통과해도 조밀 검증이 거부, 미완료·오류가 통과가 아님(research R6)
- [X] T022 [P] [US1] `tests/integration/test_casegen_planning.py`: 막힌 상자 장면에서 RRT-Connect 정확해, 근사해·끝점 불일치 해 거부, 시간 초과 `TIMEOUT`, 하위 프로세스 비정상 종료(0 아닌 코드·신호·출력 없음·깨진 출력) `ERROR`와 다음 시도 진행, 예산이 `solve` 시간 한계 합으로 계산됨, 예산 소진 `UNRESOLVED`, 시도 순서·seed·시간 한계가 기록과 같음, 상태 판정·edge 판정이 Core 공개 검사를 부름(research R5)
- [X] T023 [P] [US1] `tests/unit/test_casegen_records.py`: 최소 여유 거리 판정(고정 쌍 2개 제외, 0.02 m 경계값 포함 통과·바로 아래 `FAIL`, 예외 경로 없음), shortcut이 waypoint 제거만 하고 결정적이며 정리 후 검증 실패면 정리 전 경로 유지, 시간표가 기존 규칙과 같고 `times` 단조·유한, 저장 후 재로딩 재검증, 실측치 계산(data-model §CaseValidation 계산 방법의 각 식을 손으로 구한 값과 대조: 위치 차이, 방향 변화, 관절 경로 길이, TCP 경로 길이, 우회량, 관절 한계 여유), `auto_result`에 물리 결과가 들어가지 않음, `validation.yaml` 필드 완비(data-model §CaseValidation)

### Implementation

- [X] T024 [US1] `benchmark/motionlab_casegen/__init__.py`, `__main__.py`(CLI 골격, contracts/casegen-cli.md), `candidate.py`(후보 파일 읽기·검증), `endpoints.py`(끝점 검증·FK)를 만든다
- [X] T025 [US1] `benchmark/motionlab_casegen/direct.py`(직접 연결 판정·의도 비교)로 T020를 통과시킨다
- [X] T026 [US1] `benchmark/motionlab_casegen/dense.py`(독립 조밀 검증)로 T021을 통과시킨다
- [X] T027 [US1] `benchmark/motionlab_casegen/planning.py`(OMPL 상태·MotionValidator·planner, 이 모듈만 `ompl` import)와 `attempt.py`(시도별 하위 프로세스, seed 설정, 시간 감시, stderr 저장, 결과 분류)로 T022을 통과시킨다
- [X] T028 [US1] `benchmark/motionlab_casegen/shortcut.py`, `timing.py`, `metrics.py`, `records.py`로 T023를 통과시킨다
- [X] T029 [US1] `benchmark/motionlab_casegen/execute.py`: 참조 경로의 기구학적 재생과 물리 기반 실행을 기존 재생 API로 실행하고 결과·기록 폴더를 `validation.yaml`에 넣는다. 물리 판정은 기존 합격 규칙(research R8). 시험 `tests/integration/test_casegen_execute.py`(빈 공간 짧은 경로 두 모드 `PASS`, 기대 충돌 경로 `NOT_EVALUATED`)
- [X] T030 [US1] `env-check` 명령을 구현하고 실행해 결과를 `validation/preflight.md`에 덧붙인다(spec FR-012). 실패하면 원인과 사용자 설치 필요 항목을 보고하고 멈춘다
- [X] T031 [US1] `direct`·`plan`·`validate` 명령을 연결하고, 해석 기준 후보 하나를 quickstart §3 순서로 끝까지 실행하는 `tests/integration/test_casegen_cli.py`를 쓴다(종료 코드와 기록 파일 대조)

**Checkpoint**: 도구 단독 시험 통과.

---

## Phase 4: User Story 2 — 검토 후보 Windows 선택·로드·실행 (P2)

**Goal**: 검토 목록 후보를 실제 Windows에서 고르고 두 모드로 실행.

**Independent Test**: 시험 카탈로그(유형 2개 이상, 후보 2개 이상)로 T016 Windows 시험 통과.

- [X] T032 [US2] `promote-review`·`type-report`·`record-approval`·`revalidate-catalog` 명령을 구현한다: 승격 조건(`auto_result: PASS`, 물리 확정), 결정별 처리(data-model §사용자 결정별 처리), 승격 확인(§승격: 바뀌는 필드만 바뀌고 경로 값 동일), 결정 원문·일시 기록, 승인 뒤 자산 변경 감지(data-model §CaseApproval), 다시 검증할 때의 대조 규칙(§다시 검증할 때의 대조). 시험 `tests/integration/test_casegen_review_flow.py`(승격 거부 조건, 승격 중 경로 값이 바뀌면 거부, 수정·교체·제외 각각의 목록 변화, 승인 후 공식 카탈로그 검증 통과, 자산 변경 뒤 카탈로그 오류, 대조에서 시각·자원 차이는 무시하고 판정·수치 차이는 불일치)
- [X] T033 [US2] 시험 카탈로그 두 유형의 후보를 T032 명령으로 검토 목록에 올리고, `configs/service/review.yaml`로 서비스를 띄워 Windows에서 T016를 다시 실행한다. 결과를 `validation/windows-foundation.md`에 덧붙인다
- [X] T034 [US2] 사용자에게 실제 앱에서 시험 후보 선택·두 모드 실행·전환·오류 표시를 확인해 달라고 요청하고 결과를 `validation/windows-foundation.md`에 원문·일시와 함께 기록한다. **사용자 확인 전 Phase 5를 시작하지 않는다**

---

## Phase 5: User Story 3 — 유형별 제작과 사용자 승인 (P3)

**Goal**: 10개 유형 각각 승인 사례 2~3개. **유형마다 사용자 결정에서 멈춘다**(spec FR-032).

**유형 공통 절차**(각 유형 task 묶음의 내용):
(a) 후보 2~3개를 `experiment/benchmark-generation/<type>/<case>/candidate.yaml`로 설계한다(의도·대표 여부·장면 치수·끝점, 외부 참고 시 링크·개념) →
(b) `direct` → 의도한 `BLOCKED`면 `plan` → `validate`(물리 `PASS`/`FAIL` 확정, 최소 여유 거리 T004 기준) →
(c) 통과 후보를 `benchmark/scenes/`·`benchmark/cases/<type>/<case>/`에 두고 `promote-review` →
(d) `type-report`로 `benchmark/validation/<type>-review.md` 작성 → 서비스(`review.yaml`)로 Windows 제공 →
(e) **멈추고** 사용자 결정 요청 → (f) `record-approval`, 수정·교체 후보는 (a)부터 다시 → 승인 2개 이상이면 유형 완료.
사례를 맞추려고 Core 계약·정책·허용차를 바꿔야 하면 멈추고 영향 분석을 보고한다(spec FR-004).

- [X] T035 [US3] 01 `open-space`: Short Move, Long Move, Large Pose Change 후보로 절차 (a)–(d). 모든 사례 직접 연결 `VALID`
- [X] T036 [US3] 01 `open-space` 사용자 결정 (e)–(f). 결정 기록 후에만 T037 시작
- [X] T037 [US3] 02 `single-obstacle`: Box Side Detour, Cylinder Detour, Box Overpass 후보로 (a)–(d). 대표 사례 직접 연결 `BLOCKED`(obstacle)
- [X] T038 [US3] 02 `single-obstacle` 사용자 결정 (e)–(f)
- [X] T039 [US3] 03 `barrier`: Around Edge, Over Barrier, Alternative Side 후보로 (a)–(d)
- [X] T040 [US3] 03 `barrier` 사용자 결정 (e)–(f)
- [X] T041 [US3] 04 `cluttered-space`: Multi-Obstacle Detour, Clutter-to-Clutter, Different Route 후보로 (a)–(d). 장애물 3~5개 내외
- [X] T042 [US3] 04 `cluttered-space` 사용자 결정 (e)–(f)
- [X] T043 [US3] 05 `tabletop`: Below-to-Above, Tabletop Object Detour, Table Approach/Retract 후보로 (a)–(d). 사례별 기대 직접 판정을 의도에서 정해 근거와 함께 후보 파일에 적고 `direct` 실행 전에 고정한다. 결과에 맞춰 바꾸지 않고, 다르면 장면·끝점을 다시 설계한다. 검토 보고에 사례별 기대 판정과 근거를 보인다(spec FR-006)
- [X] T044 [US3] 05 `tabletop` 사용자 결정 (e)–(f)
- [X] T045 [US3] 06 `shelf`: Outside-to-Compartment, Inter-Level Move, Retract-and-Reach 후보로 (a)–(d)
- [X] T046 [US3] 06 `shelf` 사용자 결정 (e)–(f)
- [X] T047 [US3] 07 `narrow-passage`: Enter Passage, Through Passage, Directional Passage 후보로 (a)–(d). 통로 양옆 여유를 0.02 m보다 크게 설계하고(예외 없음), 통로 치수와 링크 여유를 `validation.yaml`·검토 보고에 기록
- [X] T048 [US3] 07 `narrow-passage` 사용자 결정 (e)–(f)
- [X] T049 [US3] 08 `container`: Outside-to-Inside, Inside-to-Outside, Different Approach 후보로 (a)–(d). 대표 사례 한 끝점 TCP 내부·다른 끝점 외부
- [X] T050 [US3] 08 `container` 사용자 결정 (e)–(f)
- [X] T051 [US3] 09 `self-collision`: Fold-to-Unfold, Posture Transition, Different Link Interaction 후보로 (a)–(d). 장애물 없는 장면, 대표 사례 직접 연결 `BLOCKED`(self)
- [X] T052 [US3] 09 `self-collision` 사용자 결정 (e)–(f)
- [X] T053 [US3] 10 `ground`: Low-to-High, Ground Avoidance, Low Reach Transition 후보로 (a)–(d). 대표 사례 직접 연결 `BLOCKED`(floor)
- [X] T054 [US3] 10 `ground` 사용자 결정 (e)–(f)

**Checkpoint**: 10개 유형 모두 승인 사례 2~3개.

---

## Phase 6: User Story 4 — 공식 카탈로그 전환과 E01 교체 (P4)

- [X] T055 [US4] `benchmark/catalog.yaml`을 확정한다: 10개 유형 × 승인 2~3개, `review.yaml`은 비움. `revalidate-catalog`로 전체 재검증하고 결과를 `validation/official-revalidation.md`에 적는다(spec SC-001–SC-004)
- [X] T056 [P] [US4] `tests/integration/test_benchmark_official.py`: 공식 카탈로그 구성(유형 10개, 유형별 2~3개, 대표 사례 존재, `pending` 0), 모든 참조 존재·해시 일치, 대표 회피 사례의 직접 연결 기록 범주가 유형 의도와 같음, `approved_kinematic_only` 사례에 예외 승인 기록. 이 시험은 회귀 자료 대조이며 Core 정확성 기준이 아니다(헌법 III)
- [X] T057 [US4] E01 경로를 입력으로 쓰는 시험을 바꾼다: `tests/integration/test_replay_benchmark_paths.py`, `test_replay_benchmark_collision.py`, `test_replay_physics.py`·`test_replay_records.py`의 E01 부분을 새 공식 사례 또는 `tests/fixtures/paths/` 독립 최소 입력으로 교체한다. 바꾸기 전후의 검증 의도·기준(정상 경로 두 모드 합격, 기대 충돌 검출, 기록 항목)을 `validation/e01-inventory.md`에 대응표로 적는다(spec FR-036)
- [X] T058 [US4] `tests/windows/win_execution.py`의 E01 승인 경로 7개 비교를 공식 사례(정상 경로와 기대 충돌 직접 경로 포함)로 바꾸고, 바꾼 대응을 `validation/e01-inventory.md`에 적는다
- [X] T059 [P] [US4] 과거 증거 표시: `benchmark/e01_v6/README.md`(새 파일: 과거 증거, 공식 실행에 쓰지 않음, 관련 단계 기록 링크), `benchmark/README.md`(공식 Benchmark 사용 안내와 과거 증거 위치), `tests/perf/README.md`에 E01 고정 입력 표시 추가. 보존 대상 파일 내용은 바꾸지 않는다
- [X] T060 [US4] `tests/unit/test_e01_active_refs.py`: research R13의 활성 범위에서 `e01_v6`·E01 사례 ID 0건, 보존 대상(`benchmark/e01_v6/` 기존 파일, `benchmark/motionlab_benchmark/`)의 SHA-256이 T001 기록과 같음(spec FR-037, SC-006). `validation/e01-inventory.md` 처리 결과 칸을 채운다

---

## Phase 7: User Story 5 — 전체 회귀와 재현 (P5)

- [X] T061 [US5] 전체 Ubuntu 시험을 실행하고(quickstart §6) T002 기준과 수집·통과·skip 목록을 대조해 `validation/regression.md`에 적는다. 줄어든 시험이 있으면 T057 대응표로 설명하고, 설명할 수 없으면 멈춘다(spec SC-007)
- [X] T062 [US5] Windows 전체 시험을 실행하고 결과를 `validation/regression.md`에 적는다(spec SC-008)
- [X] T063 [US5] 사용자 최종 확인 목록 `validation/windows-checklist.md`를 만들고(유형별 사례 선택·로드·실행·전환, 기구학 전용 표시, 오류 표시, 검토 목록 끔 상태) 사용자 확인 결과를 원문·일시와 함께 기록한다
- [X] T064 [US5] 재현 확인: 깨끗한 작업 트리에서 quickstart §5를 다시 실행해 결과가 저장된 증거와 같은지 확인하고(spec SC-010) `validation/regression.md`에 적는다

---

## Phase 8: Polish & 완료

- [X] T065 [P] `benchmark/README.md` 사용 안내(공식 사례 목록 보기, 공통 입력 읽기, 서비스 설정, 검토 목록 켜기)를 quickstart와 맞춘다
- [X] T066 [P] 완료 보고 `validation/completion-report.md`: B01–B09 관문별 증거(착수 문서 §완료 판정), 성공·실패·미실행·제한·예외 승인 목록, 유형별 승인 일시
- [X] T067 docflow 반영 안내를 `progress.md`에 적는다: 로드맵 5단계 진행 상태, `docs/architecture.md §위험과 미결정`의 공유 계약 상태, 저장소 구조(`benchmark/` 새 구성, `experiment/benchmark-generation/` 미추적)

---

## Requirement Coverage

spec 요구와 성공 기준을 맡는 task다(analyze L1 보완). 한 task가 여러 요구를 맡을 수 있다.

| 요구 | Task | 요구 | Task |
| --- | --- | --- | --- |
| FR-001 | T010, T035–T054, T056 | FR-021 | T007, T008, T010 |
| FR-002 | T032, T035–T054 | FR-022 | T007, T008, T010 |
| FR-003 | T009, T010, T015, T035–T054 | FR-023 | T008, T010 |
| FR-004 | T020, T035–T054 | FR-024 | T007, T008, T010 |
| FR-005 | T024, T035–T054 | FR-025 | T011, T012, T015, T016 |
| FR-006 | T020, T025, T043 | FR-026 | T011, T013, T015, T033 |
| FR-007 | T020, T025 | FR-027 | T011, T015, T016 |
| FR-008 | T022, T027 | FR-028 | T011, T015, T016 |
| FR-009 | T022, T027 | FR-029 | T011, T016, T062 |
| FR-010 | T022, T023, T027, T028 | FR-030 | T015, T016 |
| FR-011 | T014, T027 | FR-031 | T011, T012, T018 |
| FR-012 | T001, T030 | FR-032 | T034–T054 |
| FR-013 | T020, T024 | FR-033 | T032, T035–T054 |
| FR-014 | T021, T023, T026, T028 | FR-034 | T003 |
| FR-015 | T023, T028 | FR-035 | T055, T057–T059, T070–T074 |
| FR-016 | T029 | FR-036 | T057, T058, T071 |
| FR-017 | T029, T032 | FR-037 | T060, T070, T075 |
| FR-018 | T019, T056 | FR-038 | T061, T062, T076, T077 |
| FR-019 | T023, T028 | FR-039 | T064, T065 |
| FR-020 | T032 | | |
| SC-001 | T055, T056 | SC-006 | T060, T070, T075 |
| SC-002 | T023, T055, T056 | SC-007 | T002, T061, T076 |
| SC-003 | T029, T056 | SC-008 | T062, T063, T077 |
| SC-004 | T056 | SC-009 | T014 |
| SC-005 | T016, T017, T063 | SC-010 | T064 |

성공 기준의 판정 방법:

| 방법 | 성공 기준 |
| --- | --- |
| 자동 시험 | SC-002(카탈로그·공식 사례 회귀 시험), SC-004(공식 카탈로그 구성 시험), SC-006(제거 전 활성 참조 검색 시험), SC-007(전체 Ubuntu 시험), SC-009(의존 분리 시험) |
| 기록 대조 | SC-001(카탈로그와 `approval.yaml`), SC-006(제거 후 전체 검색과 복원 커밋 대조), SC-003(`validation.yaml` 물리 결과와 승인 예외), SC-007(T002 기준선 대조), SC-010(`revalidate-catalog` 결과와 저장 기록) |
| 사용자 확인 | SC-001(유형별 실화면 승인), SC-005(Windows 실화면, 자동 Windows 시험과 함께), SC-008(최종 사용자 확인) |

---

## Dependencies & Execution Order

- Phase 1 → Phase 2 → Phase 3(US1) → Phase 4(US2) → Phase 5(US3) → Phase 6(US4) → Phase 7(US5) → Phase 8.
- T004(사용자 수용 기준 기록)와 T034(사용자 확인)은 Phase 5 시작 조건이다.
- Phase 5 안에서는 엄격히 순서대로다: T035 → T036 → T037 → … → T054. 짝수 task(사용자 결정)가 끝나야 다음 유형을 시작한다.
- Phase 6은 T054까지 모두 끝나야 시작한다(전체 승인 뒤 교체, spec US4).
- Phase 2 안: T005 → T006, T007·T008·T009 → T010, T011 → T012, T010·T012 → T013·T014, T012 → T015 → T016 → T017.

## Parallel Opportunities

- Phase 2: T005, T007, T008, T009, T011, T014는 서로 다른 파일이라 함께 작성할 수 있다.
- Phase 3 시험: T019–T023를 함께 작성할 수 있다. 구현 T025·T026는 T024 뒤 병렬 가능.
- Phase 6: T056, T059은 T055 뒤 병렬 가능.

```text
# Phase 3 시험 병렬 예시
T020 tests/unit/test_casegen_direct.py
T021 tests/unit/test_casegen_dense.py
T023 tests/unit/test_casegen_records.py
```

## Implementation Strategy

- **MVP**: Phase 1–3(US1). 해석 장면에서 도구가 검증된 상태. 공식 사례는 없다.
- **검토 가능 상태**: + Phase 4(US2). 첫 유형 제작 전 Windows 검토 경로 확보.
- **증분**: Phase 5에서 유형 하나씩 승인. 각 유형 승인 시 커밋을 제안한다.
- **완료**: Phase 6–8. 전환·회귀·완료 보고를 모두 통과하면 최종 PASS(착수 문서 §완료 판정).

---

## Phase 9: Convergence

- [X] T068 `quickstart.md` §2와 `plan.md` §Source Code에 적힌 없는 파일 `tests/integration/test_benchmark_catalog.py`를 실제로 카탈로그 연동을 확인하는 `tests/integration/test_service_benchmark.py`로 바꾸고, quickstart §2 명령을 적힌 그대로 실행해 통과를 확인한다 per FR-039 (partial)
- [X] T069 research R9를 실제 저장 방식에 맞춘다: 정리 전 경로는 `reference-raw.yaml` 대신 `validation.yaml`의 `search.raw_waypoints`에 있고, 작업 폴더에는 `<run-id>` 단계가 없어 다시 탐색하면 이전 시도 기록을 덮어쓴다. 수정·교체 전 탐색 기록이 남지 않는다는 한계를 `validation/completion-report.md` §4에 적는다 per plan: research R9 (contradicts)

---

## Phase 10: E01 자산 제거 (2026-12-31 사용자 결정, `docs/decisions.md DEC-006`, 헌법 II)

이전 단계 `specs/`·`kickoff/`, Git 이력, 로컬 `runs/`·`experiment/`는 지우지 않는다. `experiment/core-optimization/e01-collision-checking/`은
이름만 같은 다른 실험이다. 저장소 밖의 E01 원본도 건드리지 않는다. (이 Phase의 범위다. 로컬 기록 일부와 `experiment/core-optimization/`은
이 Phase가 끝난 뒤 사용자 승인으로 따로 지웠다: [e01-inventory.md](validation/e01-inventory.md) §8)

- [X] T070 제거 전 확인: `tests/unit/test_e01_active_refs.py`를 실행해 활성 참조 0건을 확인하고, 커밋 `deb9bfbef`의 `benchmark/e01_v6/`·`benchmark/motionlab_benchmark/` 파일 59개가 `validation/e01-preserved.sha256`과 같은지 대조해 `validation/e01-inventory.md`에 적는다(spec FR-037, SC-006)
- [X] T071 T073에서 지울 시험을 하나씩 살펴 Core 동작을 독립 기준값으로 확인하는 시험을 남긴다. `tests/unit/test_benchmark_clearance.py`의 `test_fixed_pair_distance_at_multiple_joint_states`는 기대값·허용차·seed를 바꾸지 않고 `tests/unit/test_collision_fixed_pairs.py`로 옮긴다. 제거·이전 목록과 이유를 `validation/e01-inventory.md`에 적는다(spec FR-036)
- [X] T072 `tests/perf/`의 고정 입력을 공식 사례로 바꾼다: `common.py`의 조건별 경로, `bench.py`의 기대 작업량, `prepare.py`의 경로 위치, `compare.py`의 진단 장면과 `--benchmark` 비교(`motionlab_benchmark` 재검증 대신 공식 카탈로그 재검증), `README.md`. 자유·상자 우회·원기둥 우회·기대 충돌의 네 갈래를 유지한다. 바꾼 도구로 같은 커밋끼리 비교해 차이 0을 확인한다. 4단계 측정값과 직접 비교하지 않음을 README에 적는다
- [X] T073 `benchmark/e01_v6/`, `benchmark/motionlab_benchmark/`, 전용 시험(`tests/unit/test_benchmark_clearance.py`, `test_benchmark_convert.py`, `test_benchmark_source.py`, `test_e01_active_refs.py`, `tests/integration/test_benchmark_artifacts.py`, `test_benchmark_revalidate.py`, `test_benchmark_source_real.py`), `tests/_benchmark_fixture.py`, `tests/fixtures/benchmark/`를 제거한다. T070–T072가 끝나야 시작한다(spec FR-035)
- [X] T074 남은 언급을 정리한다: `tests/unit/test_dependency_direction.py`(제거한 패키지의 import와 검사. Core·통신·Viewer의 제작 도구·OMPL 분리 검사는 유지), `benchmark/README.md`, `core/motionlab_core/service/config.py` 주석, `tests/unit/test_service_config.py`, `test_service_catalog.py`, `tests/integration/test_service_benchmark.py`, `test_service_commands.py`의 설명, 옮긴 시험을 가리키는 `tests/fixtures/benchmark-gen/README.md`·`tests/unit/test_casegen_records.py`. 이전 설정 키 거부 시험은 유지한다
- [X] T075 quickstart §5의 `git grep`을 실행해 출력 0건을 확인하고, 제거한 파일 수·시험 수·옮긴 시험·복원 커밋을 `validation/e01-inventory.md`에 적는다(spec FR-037, SC-006)
- [X] T076 전체 Ubuntu 시험과 공식 사례 29개 재검증(quickstart §5, §6)을 실행하고, T061 기준에서 줄어든 시험을 T071 목록으로 설명해 `validation/regression.md`에 적는다. 설명할 수 없는 차이가 있으면 멈춘다(spec SC-007, SC-010)
- [X] T077 Windows 전체 시험을 실행해 `validation/regression.md`에 적는다(spec SC-008)
- [X] T078 `validation/completion-report.md`에 제거 결과와 재검증 결과를 더하고, `docs/roadmap.md §의존성과 위험`의 "E01 자산 제거" 항목을 끝난 상태로 바꾸는 docflow 안내를 `progress.md`에 적는다
