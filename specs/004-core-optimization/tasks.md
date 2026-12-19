---

description: "Task list for core-optimization"
---

# Tasks: Core 계산 및 검증 최적화 (core-optimization)

**Input**: Design documents from `/specs/004-core-optimization/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: 포함한다. 헌법 III·VIII이 요구한다. 새 시험의 기대값은 독립 기준(해석해, `tests/reference/`, 판정식의 직접 구현)에서만
얻고, 변경 전 코드의 출력은 `tests/perf/`의 비교 도구에서만 쓴다(research R5, R6). 허용차는 `configs/validation/tolerances.yaml`에서
읽는다. 기존 시험의 입력·임계값은 바꾸지 않고, 기존 시험 파일은 `tests/integration/test_replay_physics.py`에 시험 하나를 더하는
것 말고는 고치지 않는다.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- 경로는 저장소 루트 기준이다(plan §Project Structure). Ubuntu 시험은 `$PY -m pytest`(quickstart §전제), Windows 시험은 Windows
  PowerShell에서 `&`로 `tests/windows/run.py`를 실행한다. WSL 셸에서 Windows venv의 `python.exe`를 직접 실행하지 않는다(`AGENTS.md`).
- 성능 측정(Phase 7)은 다른 시험과 동시에 실행하지 않는다(contracts/perf-comparison.md §반복과 순서).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: 반영 전 기준·근거·환경 확인

- [X] T001 반영 전 확인을 하고 `specs/004-core-optimization/validation/preflight.md`에 적는다: 현재 HEAD, `git diff --stat fccf01c 3dc47cc -- core configs tests benchmark visualization`가 비어 있음, E05·E06·통합 패치 SHA-256이 research R1 값과 같음, 두 개별 패치의 `git apply --check -p2` 결과(quickstart §1). 하나라도 다르면 멈추고 보고한다(spec FR-019)
- [X] T002 Ubuntu 인터프리터 경로와 Python·MuJoCo·NumPy·SciPy 버전, Windows venv의 같은 정보(PowerShell에서 `&`로 import 확인)를 `validation/preflight.md`에 적는다. E11 기록(Python 3.14.8, MuJoCo 3.17.0, NumPy 2.4.6)과 다르면 차이를 적고 보고한다
- [X] T003 변경 전 `3dc47cc`에서 전체 Ubuntu 시험(`$PY -m pytest -rs`)을 실행해 수집 수와 결과를 `validation/preflight.md`에 적는다. 이 수가 이후 SC-001 비교의 기준이다

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: 변경 전후 기능 비교 도구. US1–US4의 "변경 전 공식 코드와 같음" 확인이 여기에 기댄다

**⚠️ CRITICAL**: 이 단계가 끝나고 base 대 base 비교가 차이 0을 내기 전에는 `core/`를 바꾸지 않는다

- [X] T004 [P] `tests/perf/README.md`(목적, pytest 수집 대상이 아님, quickstart §4·§6을 가리킴)와 `tests/perf/common.py`(저장소 경로, SHA-256, 환경 기록: 인터프리터·패키지 버전·플랫폼·CPU·전원 상태)를 만든다
- [X] T005 `tests/perf/prepare.py`를 만든다: `--batch`, `--base`, `--candidate`. 커밋은 `git archive`로, `--candidate WORKTREE`는 작업 트리의 추적·미추적(무시 제외) 파일(`git ls-files -co --exclude-standard`)을 복사해 `runs/perf/<batch-id>/src/{base,candidate}/`에 두고(WORKTREE면 `git diff HEAD`의 SHA-256과 미추적 파일 목록을 기록), contracts/perf-comparison.md §조건의 11개 조건 YAML을 `config/<variant>/`에 만들고(경로·정책·허용차는 각 사본의 절대 경로, `output_dir`은 `raw/<variant>/<id>/`, 시간표·기록 설정은 예시 그대로), 사본의 `core/`·`configs/` 해시와 `env-before.json`을 남긴다
- [X] T006 `tests/perf/records.py`를 만든다: contracts/perf-comparison.md §기능 결과 정규화대로 CSV 네 개는 바이트 비교, `summary.csv`는 제외 열(`run_id`, 시작·종료 시각, 경과 시간·CPU·RSS 열, 버전, Git commit·dirty, `config_sha256`)을 뺀 나머지 비교, `config_sha256`은 자기 파일과 일치 확인, 정규화 결과의 SHA-256(`result_digest`). 실제 `summary.csv` 열 목록을 상수로 두고, 모르는 열이 나오면 오류로 멈춘다
- [X] T007 `tests/perf/compare.py`를 만든다. 각 비교군 사본을 독립 프로세스로 실행해 결과를 JSON으로 받고 대조한다(research R6). `--diagnostics`: (1) 충돌 — 기본·Box·여러 장애물 장면과 고정 seed 관절 상태의 `check_state`·`distance`·`check_interval` 결과(판정, 최소 거리 쌍, 위반 목록과 순서, 최근접점, 미완료 사유, 표본 수), (2) 회전 — 고정 seed SO(3)·축별·경계·오류 행렬의 판정·`matrix_to_quat` 결과·오류, FK 상태의 TCP·링크 Pose, (3) Pose 오차 — 고정 seed Pose 쌍과 경계·오류 입력의 `pose_error` 값(비트 단위)·오류. 오류는 클래스·코드·필드·메시지로 비교. `--replays`: 11조건을 비교군마다 한 번 실행해 T006으로 대조. `--benchmark`: 승인 E01 v6 36사례를 원본 보호 사본으로 비교군마다 재검증하고 사례별 비교 상태·사유·진단·추적 정보와 원본 SHA-256 전후를 대조(research R10). 결과는 `runs/perf/<batch-id>/compare-*.json`과 요약 출력
- [X] T008 base 대 base로 T005–T007을 실행해(`--candidate 3dc47cc`) 진단·재생·Benchmark 비교 차이가 0이고 Benchmark 분류가 MATCH 28 / MISMATCH 8인지 확인한다. 결과를 `validation/preflight.md`에 적는다. 차이가 나면 도구를 고친다(정규화 제외 열을 늘려 맞추지 않는다)

**Checkpoint**: 비교 도구가 같은 코드에 대해 차이 0을 냄. 커밋 제안

---

## Phase 3: User Story 1 - 충돌 검사가 같은 결과를 더 적은 비용으로 낸다 (Priority: P1) 🎯 MVP

**Goal**: E05 반영(spec FR-001–FR-006)

**Independent Test**: E05만 반영한 상태에서 새 시험과 기존 충돌 시험이 통과하고, `compare.py --diagnostics`의 충돌 결과가 base와 같다

- [X] T009 [US1] `tests/integration/test_collision_result_selection.py`를 만든다(research R5). 기대값은 `tests/reference/ref_geometry.py`, 판정 규칙(collision-policy.md), `PairDistance` 생성자 계약(`contracts.py`의 `_to_float` 오류 정의)에서 얻고 변경 전 코드의 출력은 쓰지 않는다. 확인: `_geom_distance`를 감싼 호출 기록으로 호출 수 = 검사 대상 쌍 수이고 순서가 `_pairs.checked`와 같음, `PairDistance` 생성이 최소 거리 쌍과 위반쌍의 합집합 수와 같음(최소=위반이면 같은 객체), 최소 거리 동률 시 첫 쌍, margin 직전·경계(거리 = margin은 위반)·직후, 단일·복수 위반과 순서, 바꿔 끼운 거리 함수로 만든 반환 제외 쌍의 비유한 거리·비유한 최근접점 → `INCOMPLETE`(`NON_FINITE_DISTANCE`)·위반 `()`·유효 쌍 중 최소 거리 유지, 모든 쌍 비유한 → 최소 거리 `None`, 반환 제외 쌍의 비수치 거리 자료형 → 생성자 계약과 같은 `CoreError`(`INVALID_INPUT`, 필드 `distance`, 메시지), `check_interval` 표본 수·중단 위치·미완료, 반환 배열 독립성·읽기 전용, 입력 관절 배열 불변. 생성 수 시험은 반영 전에 실패해야 한다(실패를 확인하고 기록)
- [X] T010 [US1] E05를 반영한다: `e05-results-only.patch`의 SHA-256(`e2be9fad…c4cc4`)을 다시 확인하고 `git apply -p2`로 `core/motionlab_core/collision.py`에 적용한다. 패치 밖의 줄은 고치지 않는다(contracts/internal-equivalence.md §E05)
- [X] T011 [US1] T009와 기존 충돌 시험(`tests/integration/test_collision_state.py`, `test_collision_interval.py`, `test_collision_policy.py`, `test_error_coverage.py`)을 실행해 통과를 확인하고, `prepare.py --candidate WORKTREE` 뒤 `compare.py --diagnostics`의 충돌 결과가 base와 차이 0인지 확인한다. 결과를 `validation/equivalence.md`에 적는다

**Checkpoint**: E05 단독으로 동등성 확인. 커밋 제안

---

## Phase 4: User Story 2 - 회전 유효성 판정이 같고 더 빠르다 (Priority: P2)

**Goal**: E06 반영(spec FR-007–FR-009)

**Independent Test**: E06을 더한 상태에서 새 시험과 기존 변환 시험이 통과하고, 회전 진단이 base와 같다

- [X] T012 [P] [US2] `tests/unit/test_rotation_validity.py`를 만든다(research R5). 기대 판정은 시험 안에서 직접 구현한 `np.allclose(MᵀM, I, rtol=0, atol=tol)`와 `abs(det(M) − 1) > tol`에서 얻고 `tol`은 `QUAT_NORM_TOL`에서 읽는다. 확인: 항등·축별·복합·고정 seed SO(3)와 실제 FK 회전 통과, 직교성 오차 허용차 안·경계(정확히 tol)·밖, 행렬식 경계, 반사·특이·비직교 스케일·전단 거부, NaN/Inf → `NON_FINITE`, 유한 입력의 중간 overflow → 거부, 잘못된 shape → `DIMENSION_MISMATCH`, 실수가 아닌 입력 → `INVALID_INPUT`, 오류 판정 순서(유한성 위반이 직교성보다 먼저)와 메시지, `_EYE3` 쓰기 시도 실패, 입력·이전 반환 결과 불변, `matrix_to_quat` 결과의 순서·canonical 부호(해석 기준)
- [X] T013 [US2] E06을 반영한다: `e06-rotation-check.patch`의 SHA-256(`e6f05778…e8a7a`)을 확인하고 `git apply -p2`로 `core/motionlab_core/transforms.py`에 적용한다(contracts/internal-equivalence.md §E06)
- [X] T014 [US2] T012와 기존 `tests/unit/test_transforms.py`, `tests/integration/test_kinematics.py`를 실행해 통과를 확인하고, `compare.py --diagnostics`의 회전 결과가 base와 차이 0인지 확인해(`prepare.py --candidate WORKTREE`) `validation/equivalence.md`에 적는다

**Checkpoint**: E05+E06 동등성 확인. 커밋 제안

---

## Phase 5: User Story 3 - 물리 기반 실행의 Pose 오차가 같고 더 빠르다 (Priority: P3)

**Goal**: E08-A를 공유 계산식으로 반영(spec FR-010–FR-013, clarify 2026-12-18)

**Independent Test**: 공개·내부 Pose 오차가 비트 단위로 같고, 물리 실행 기록과 Pose 오차 진단이 base와 같다

- [X] T015 [P] [US3] `tests/unit/test_pose_error_paths.py`를 만든다(spec FR-013, research R5). 확인: (1) `quat_multiply`가 손으로 계산한 Hamilton 곱·축별 회전 합성과 같음, (2) 위치 오차가 해석 거리와 같고 방향 오차가 해석 각도(동일 회전 0, q와 −q 0, 축별 θ, π 부근, 미세 각)와 `tolerances.yaml` 허용차 안에서 같음, (3) 같은 입력에서 `_pose_error_poses`와 `pose_error`의 두 값이 `float64` 비트 단위로 같고(`struct.pack('<d', …)` 비교) 반환이 `tuple[float, float]`, 고정 seed Pose 200쌍과 실제 TCP Pose 포함, (4) 비유한 위치·Quaternion, 영·비단위 Quaternion(norm 허용차 안·경계·밖), `Pose` 하위 타입, `Pose`가 아닌 객체 입력에서 두 함수의 결과 또는 오류(클래스·코드·필드·메시지)가 같음, (5) 입력 배열 불변. 반영 전에는 `_pose_error_poses`가 없어 실패한다(확인하고 기록)
- [X] T016 [P] [US3] `tests/integration/test_replay_physics.py`에 시험 하나를 더한다: 승인 경로 하나의 물리 기반 실행에서 `_pose_error_poses`를 감싼 기록기로 step마다 호출 인자와 반환을 모으고, 같은 인자에 대한 `pose_error` 반환과 비트 단위로 같은지, 호출 수가 step 수와 같은지, 기록 `timeseries.csv`의 `tcp_pos_err_m`·`tcp_rot_err_rad`가 그 값과 같은지 확인한다. 기존 시험은 고치지 않는다
- [X] T017 [US3] `core/motionlab_core/transforms.py`에 contracts/internal-equivalence.md §E08-A대로 `_hamilton`과 `_pose_error_values`를 두고 `quat_multiply`·`pose_error`가 이를 쓰게 바꾸며, `_pose_error_poses`를 더한다. 성분 식·연산 순서는 현재 `quat_multiply`와 같게 하고, 켤레는 `x·−1.0`으로 만든다. `__all__`은 바꾸지 않는다
- [X] T018 [US3] `core/motionlab_core/replay.py`의 `PathExecution._physics_tick()`에서 `pose_error(ref_tcp, tcp)`를 `_pose_error_poses(ref_tcp, tcp)`로 바꾸고 import를 맞춘다. 다른 줄은 바꾸지 않는다
- [X] T019 [US3] T015, T016과 기존 `tests/unit/test_transforms.py`, `tests/integration/test_replay_physics.py`, `test_replay_records.py`를 실행해 통과를 확인하고, `compare.py --diagnostics`의 Pose 오차 결과(공개 `pose_error`의 base 대비 비트 단위)와 `--replays`의 물리 조건 5개가 base와 차이 0인지(`prepare.py --candidate WORKTREE`) 확인해 `validation/equivalence.md`에 적는다

**Checkpoint**: 세 변경 모두 반영, 단위 동등성 확인. 커밋 제안

---

## Phase 6: User Story 4 - 기존 기능 전체가 그대로 동작한다 (Priority: P4)

**Goal**: 통합 회귀(spec FR-014–FR-018, SC-001, SC-003–SC-005, SC-008)

**Independent Test**: 세 변경이 들어간 공식 코드로 전체 Ubuntu 시험, 기능 비교, Benchmark 36사례, 실제 Windows 시험이 통과한다

- [X] T020 [US4] 전체 Ubuntu 시험 `$PY -m pytest -rs --motionlab-record-dir=baseline/core-optimization/pytest`를 실행한다. 실패 0, skip 목록이 T003과 같고 사유가 기존 환경 조건뿐인지(spec SC-001), 수집 수 = T003 수 + 새 시험 수인지 확인하고 `git diff --stat 3dc47cc -- tests/`가 새 파일 세 개와 `test_replay_physics.py` 추가분뿐인지 확인한다. `validation/regression.md`에 적는다. 실패가 나면 최초 실패와 같은 환경의 재확인 결과를 함께 남기고 환경 원인·flaky·신규 회귀를 구분한다
- [X] T021 [US4] 세 변경을 반영한 승인 커밋(Phase 5 Checkpoint)으로 `prepare.py --candidate <커밋>` 뒤 `compare.py --diagnostics --replays --benchmark`를 실행한다. 진단·11조건 재생 차이 0, Benchmark 기존 MATCH 손실 0·신규 불일치 0·기대 충돌 누락 0·기존 불일치 사유·분류 동일, 원본 SHA-256 동일(spec SC-003, SC-004). `validation/regression.md`에 적는다
- [X] T022 [US4] 실제 Windows 전체 시험을 Windows PowerShell에서 `&`로 실행한다(quickstart §5). 23개 통과, `win_execution.py`의 승인 경로 7개 Viewer 결과와 headless 일치, `windows` 정량 기준 충족, 결과 폴더 `runs/windows/<RunId>/`를 `validation/regression.md`에 적는다(spec SC-005, research R9). 에이전트가 Windows를 실행할 수 없으면 사용자에게 명령을 안내하고 결과를 받는다
- [X] T023 [US4] 공개 계약 무변경을 확인한다(quickstart §7, spec SC-008): `git diff --stat 3dc47cc -- configs core/motionlab_core/contracts.py core/motionlab_core/errors.py core/motionlab_protocol visualization`가 비어 있고, `core/`의 변경 파일이 `collision.py`·`transforms.py`·`replay.py`뿐이며, `transforms.__all__`과 `motionlab_core` 공개 이름이 같음. `validation/regression.md`에 적는다

**Checkpoint**: 정확성·회귀 관문 통과. 커밋 제안. 여기서 실패가 있으면 Phase 7로 가지 않는다(contracts/perf-comparison.md, E11 README §4 P2)

---

## Phase 7: User Story 5 - 개선 효과를 재현 가능하게 측정하고 판정한다 (Priority: P5)

**Goal**: spec FR-020–FR-023, SC-006, SC-007, SC-009

**Independent Test**: 기록된 명령으로 비교 측정을 실행해 요약과 판정이 남고, 같은 절차로 다시 얻을 수 있다

- [X] T024 [P] [US5] `tests/perf/worker.py`를 만든다: 비교군 사본 하나에서 지속 실행하며 요청마다 `load_replay_config` 진입부터 `execute_replay` 반환·요청 자원 정리까지 `perf_counter_ns`, 요청 전후 CPU user/system, RSS를 재고, 결과 기록 폴더를 돌려준다. 준비 3회 직후 RSS(`rss_after_prep`)와 요청마다 요청 직후 RSS를 기록한다. 기동·import·준비와 명령 전송 시간은 따로 기록한다(contracts/perf-comparison.md §측정 경계, §통계와 판정)
- [X] T025 [US5] `tests/perf/bench.py`를 만든다: `--stage pilot|main`, `--pairs`, `--conditions`. 60초 안정화, Warm 준비 3회(집계 제외), 홀수 쌍 base→candidate·짝수 쌍 candidate→base, Cold는 `python -m motionlab_core.replay_run --config <cfg>`를 자식으로 실행해 시작 직전부터 회수까지 재고 자식 CPU·peak RSS 기록, 실행마다 T006으로 `result_digest`·표본/step 수 확인, `pairs.jsonl`에 data-model §3.3 필드 기록, 무효 쌍은 양쪽 함께 표시하고 같은 방식으로 보충, `env-after.json`. 두 비교군을 병렬로 돌리지 않는다
- [X] T026 [P] [US5] `tests/unit/test_perf_summarize.py`를 만든다: 손으로 계산한 작은 표본으로 선형 분위수 p50/p95, 개선율·악화율·속도비 식, 고정 seed bootstrap의 재현성, 무효 쌍 제외, CPU p50 증가율과 RSS 증가율 식, 관문 판정(p50 10%·p95 5%·CPU 5%·RSS 5% 경계값 포함)이 contracts/perf-comparison.md §통계와 판정과 같은지 확인한다
- [X] T027 [US5] `tests/perf/summarize.py`를 만든다: `pairs.jsonl`로 조건별 지표·95% CI·CPU p50 증가율·Warm 워커별 RSS 증가율·관문 판정(p50·p95·CPU·메모리)·무효/보충 기록을 계산하고 `--publish`로 `baseline/core-optimization/<batch-id>/summary.json`·`summary.md`·`commands.txt`를 쓴다(data-model §3.4). T026 통과
- [X] T028 [US5] pilot: 새 배치에서 11조건 각 1쌍 이상 실행해 작업량(E11: Free 172표본/1,855 step, Box 331/2,647, Cylinder 593/3,957, Edge 315표본)·판정·`result_digest` 일치, 측정 경계, 예상 소요를 확인한다. W-P-CYL 개선율이 10% 근처거나 그 밑이면 본 측정 전에 멈추고 보고한다(research R3 위험). 결과를 `validation/performance.md`에 적는다
- [X] T029 [US5] 본 배치: 새 배치(`prepare.py --candidate <Phase 6 승인 커밋>`부터. WORKTREE는 쓰지 않는다)로 11조건 × 40쌍을 실행하고 `summarize.py --publish`한다. 실행 중 다른 작업을 하지 않는다. 관문 판정과 무효·보충을 `validation/performance.md`에 적는다
- [X] T030 [US5] 독립 재확인: 새 배치·새 사본·새 워커로 T029를 반복하고 판정을 적는다
- [X] T035 [US5] 메모리 배치(2026-12-18 사용자 결정, spec FR-022·SC-007, contracts/perf-comparison.md §통계와 판정 메모리 관문): `tests/perf/memory.py`와 그 판정 식 시험을 만들고, 짧은 시험으로 소요 시간을 보고한 뒤 새 배치(`prepare.py --candidate <Phase 6 승인 커밋>`)에서 Warm 7조건 × 비교군별 새 워커 × 준비 3회 + 측정 요청 300회, 25회마다 `malloc_trim(0)` 직후 RSS를 기록해 (1) 후보 `trim_rss(300) − trim_rss(50)` ≤ base + 5 MB, (2) 후보 `trim_rss(300)` ≤ base × 1.05를 판정한다. 결과를 `validation/performance.md`에 적는다. 미달하면 기준을 더 바꾸지 않고 `FAIL`로 확정한다. 변경 이유: 지연 배치 3개에서 trim 뒤 base·후보 차이가 4 MB 이하였고 미달 조건이 배치마다 달라, 지연 배치의 요청 직후 RSS가 할당기 보유 메모리를 쟀다
- [X] T031 [US5] 대상 재확인(contracts/perf-comparison.md §통계와 판정의 조건에 해당할 때만): 해당 조건과 두 대표 조건을 새 배치에서 40쌍씩 한 번 실행한다. 해당하지 않으면 "해당 없음"과 근거를 적는다. 유효한 실패 배치는 지우지 않는다. 메모리는 판정하지 않는다(메모리 관문은 T035, 2026-12-18 사용자 결정)
- [X] T036 [US5] 메모리 미달 원인 진단(2026-12-19 사용자 결정, 판정에 쓰지 않음, 최종 판정 `FAIL`은 바꾸지 않음): `tests/perf/memdiag.py`로 W-K-BOX·W-K-EDGE와 대조 W-K-FREE에서 비교군마다 새 워커 3개(요청 150회)와 `tracemalloc` 워커 1개(요청 50회)를 차례로 실행하고, 25회마다 `gc.collect()`·`malloc_trim(0)` 뒤 RSS, `mallinfo2` 사용 중 바이트, CPython 블록 수, gc 객체 수를 기록한다. 결과를 `validation/memory-diagnosis.md`에 적는다
- [X] T037 [US5] 메모리 관문 재판정(2026-12-19 사용자 결정, spec FR-022·SC-007): `tests/perf/memdiag.py`에 `--judge`(워커 3개 중앙값으로 (1)·(2) 판정)와 판정 식 시험을 더하고 도구를 커밋한 뒤, 새 배치(`prepare.py --base 3dc47cc --candidate dacc22eeb`)에서 Warm 7조건 × 비교군별 워커 3개 × 준비 3회 + 요청 300회, 50회마다 `in_use(n)`을 기록해 판정한다. 결과를 `validation/performance.md`와 `validation/completion-report.md`에 적는다. 미달하면 기준을 더 바꾸지 않고 `FAIL`로 확정한다

**Checkpoint**: 두 배치 판정 완료. 커밋 제안

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: 판정·문서 정합성

- [X] T032 `specs/004-core-optimization/validation/completion-report.md`를 쓴다: 시험 수와 결과(성공·실패·미실행), 동등성·회귀·Benchmark·Windows 결과, 두 배치와 대상 재확인 판정, 최종 판정(`PASS`/`HOLD`/`FAIL`, data-model §3.5), E11 대비 차이(특히 E08-A), 한계. `HOLD`·`FAIL`이면 완료로 보고하지 않는다(spec FR-023)
- [X] T033 기존 계약 문서(`specs/001-core-foundation/contracts/core-api.md`, `collision-policy.md`, `data-model.md`, `specs/002-benchmark-path-execution/contracts/replay-api.md`, `replay-config-and-records.md`)와 바뀐 코드의 docstring·주석이 여전히 일치하는지 확인한다. 의미가 바뀐 곳이 있으면 멈추고 영향 분석을 보고한다(헌법 VIII)
- [X] T034 quickstart.md의 절차를 처음부터 따라 실행해 명령과 기대 결과가 실제와 맞는지 확인하고, 다르면 quickstart.md를 고친다. 완료 보고에 docflow 수정 안내(`docs/requirements.md §미결정` 4단계 기준 확정, `docs/roadmap.md` 4단계 상태, `experiment/` 링크 처리)를 적는다

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: 바로 시작. T001이 실패하면 멈춤
- **Foundational (Phase 2)**: Phase 1 뒤. US1–US4를 막는다
- **US1 (Phase 3)** → **US2 (Phase 4)** → **US3 (Phase 5)**: 순서대로. US2와 US3은 같은 `transforms.py`를 바꾸고(research R11), 각 단계의 비교가 앞 단계를 포함한 상태에서 원인을 좁힌다
- **US4 (Phase 6)**: US1–US3 모두 뒤
- **US5 (Phase 7)**: US4 통과 뒤. T024·T026은 Phase 2 뒤 언제든 작성할 수 있지만 측정(T028–T031)은 US4 뒤
- **Polish (Phase 8)**: 모든 단계 뒤

### Within Each User Story

- 새 시험을 먼저 쓰고(구조 시험의 반영 전 실패 확인), 반영하고, 시험과 비교를 실행한다
- 단계마다 비교 차이가 0이 아니면 다음 단계로 가지 않는다

### Parallel Opportunities

- T004는 다른 Phase 2 작업과 다른 파일이다
- T012(US2 시험)와 T015·T016(US3 시험)은 Phase 2 뒤 미리 쓸 수 있다(서로 다른 파일)
- T024, T026은 서로 다른 파일이라 함께 쓸 수 있다
- 측정(T028–T031)과 다른 시험은 절대 병렬로 실행하지 않는다

---

## Parallel Example: User Story 3

```bash
# 반영 전에 두 시험을 함께 작성:
Task: "tests/unit/test_pose_error_paths.py 작성 (T015)"
Task: "tests/integration/test_replay_physics.py에 step별 일치 시험 추가 (T016)"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1–2: 기준 확인과 비교 도구(차이 0 자기 확인)
2. Phase 3: E05 반영과 동등성 확인 — 가장 큰 개선이 들어간 상태로 검토 가능
3. **STOP and VALIDATE**: 충돌 시험·진단 비교 결과 확인, 커밋 제안

### Incremental Delivery

1. E05 → E06 → E08-A를 하나씩 반영하고 단계마다 동등성 확인·커밋 제안
2. 통합 회귀(US4)를 통과한 뒤에만 성능 측정(US5)
3. 본 배치와 독립 재확인이 모두 관문을 넘으면 완료 보고, 아니면 `HOLD`/`FAIL`로 보고하고 멈춘다

---

## Notes

- 커밋은 각 Checkpoint에서 제안하고 승인받아 한다. push하지 않는다
- 측정 중 원인을 모르는 느린 배치가 나와도 결과를 숨기지 않는다
- 허용차·입력·반복 규모를 결과를 본 뒤 바꾸지 않는다
