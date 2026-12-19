# Core 최적화 변경별 동등성 검증

## Phase 3 — E05 충돌 결과 객체 선택 생성 (T009–T011)

- 확인일: 2026-12-18 (KST).
- 기준: `3dc47cc7176bed7199d2fe15bbf565b30f7e3571`. E05 반영 전 HEAD: `160344434`.
- 요구: spec FR-001–FR-006, contracts/internal-equivalence.md §E05.
- Ubuntu 환경은 preflight와 같다(Python 3.14.8, MuJoCo 3.17.0, NumPy 2.4.6, SciPy 1.18.1). Menagerie 커밋 `8161bba264d7fa7c99ca301e91e7fb44737676ad`.

### T009 — 반영 전 신규 시험

독립 해석 기준 `tests/reference/ref_geometry.py`, 충돌 정책 및 `PairDistance` 생성자 계약을 사용했다.
반영 전 공식 코드의 출력은 기대값으로 사용하지 않았다.

`/home/seolj/miniforge3/envs/motionlab/bin/python -m pytest -q tests/integration/test_collision_result_selection.py`

수집 14개, 통과 10개, 예상 실패 4개, skip 0개, 3.29초, 종료 코드 1.
네 실패 모두 `test_only_returned_pairs_are_constructed`의 생성 수 검증에서 발생했다.

| 사례 | 기존 생성 수 | 계약상 반환 대상 수 |
| --- | ---: | ---: |
| 유효 | 38 | 1 |
| 단일 위반 | 38 | 1 |
| 복수 위반 | 38 | 3 |
| 미완료 | 38 | 1 |

### T010 — 패치 반영

- `e05-results-only.patch` SHA-256: `e2be9fad4d06ea9664dd2b5237f1328c1c15d639d91f40f750cea301f56c4cc4` (research R1 및 preflight와 일치).
- `git apply --check -p2`와 `git apply -p2` 성공.
- 반영 후 `core/motionlab_core/collision.py`의 Git blob 해시는 `0cf321a17e98f23f1dd818d03a24134bd84a2170`로 패치의 대상 blob 접두사와 일치한다. 44줄 추가, 8줄 삭제.

### T011 — 반영 후 시험 및 변경 전후 비교

```bash
PY=/home/seolj/miniforge3/envs/motionlab/bin/python
$PY -m pytest -rs --motionlab-record-dir=runs/perf/phase3-e05-20261218/pytest \
  tests/integration/test_collision_result_selection.py \
  tests/integration/test_collision_state.py \
  tests/integration/test_collision_interval.py \
  tests/integration/test_collision_policy.py \
  tests/integration/test_error_coverage.py
$PY tests/perf/prepare.py --batch phase3-e05-20261218 --base 3dc47cc --candidate WORKTREE
$PY tests/perf/compare.py --batch phase3-e05-20261218 --diagnostics
```

신규 14개와 기존 82개, 총 96개 통과, 실패·오류·skip 0개, 종료 코드 0.
최초 실행 8.97초, 세션 기록을 추가한 재실행 6.61초.
재실행의 자원 기록은 `runs/perf/phase3-e05-20261218/pytest/20261218T083020Z-ee2a0e/summary.csv`에 있다.
기록상 경과 시간 6.661초, CPU user 5.86초 및 system 1.62초, peak RSS 345.766 MiB이다.
공식 성능 배치는 Phase 7에서 진행한다.

비교군 사본과 환경·소스 해시는 `runs/perf/phase3-e05-20261218/`에 있다.
`compare-diagnostics.json`의 충돌(기본·Box·Multi 장면), 회전 및 Pose 오차 결과 차이 모두 0건,
종료 코드 0. 기존 Core 소스·설정·자산과 비교했을 때 변경된 Core 파일은 `collision.py`뿐이다.

명세 US1의 기구학적 재생 독립 검증을 위해 동일 배치에서
`$PY tests/perf/compare.py --batch phase3-e05-20261218 --replays`도 실행했다.
11조건 모두 정규화 기록 차이 0, 종료 코드 0. 결과는 `compare-replays.json`에 있다.

| 조건 | 표본 | step | 양쪽 판정 |
| --- | ---: | ---: | --- |
| W-K-FREE, C-K-FREE | 172 | 0 | VALID |
| W-K-BOX | 331 | 0 | VALID |
| W-K-CYL, C-K-CYL | 593 | 0 | VALID |
| W-K-EDGE | 315 | 0 | INVALID(기대 충돌) |
| W-P-FREE, C-P-FREE | — | 1,855 | PASS |
| W-P-BOX | — | 2,647 | PASS |
| W-P-CYL, C-P-CYL | — | 3,957 | PASS |

`sources.json`의 양쪽 Core·설정·Menagerie 파일 69개 해시 중 차이는 `collision.py` 1개다.
전체 회귀·Benchmark·Windows 검증 및 공식 성능 측정은 Phase 6–7에서 진행한다.

T009–T011 완료.

## Phase 4 — E06 회전 유효성 검사 (T012–T014)

- 확인일: 2026-12-18 (KST).
- 기준: `3dc47cc7176bed7199d2fe15bbf565b30f7e3571`. E05 반영 후 HEAD: `834043736`.
- 요구: spec FR-007–FR-009, contracts/internal-equivalence.md §E06.
- Ubuntu 환경은 preflight와 같다(Python 3.14.8, MuJoCo 3.17.0, NumPy 2.4.6, SciPy 1.18.1). Menagerie 커밋 `8161bba264d7fa7c99ca301e91e7fb44737676ad`.

### T012 — 반영 전 신규 시험

독립 `np.allclose` 및 행렬식 판정식, SciPy Rotation의 canonical Quaternion을 기준으로 썼다.
직교성 경계는 전단 행렬의 비대각 원소를 `QUAT_NORM_TOL` 및 그 양옆의 표현 가능한 값으로 설정했다.
행렬식 경계는 직교성 허용차 안에서 표현 가능한 값으로 문턱 양쪽을 확인했다.
고정 seed 20261218로 SO(3) 200개와 실제 MuJoCo FK 상태 5개의 TCP·링크 회전을 검증한다.

`/home/seolj/miniforge3/envs/motionlab/bin/python -m pytest -q tests/unit/test_rotation_validity.py`

수집 24개, 통과 23개, 예상 실패 1개(`test_identity_constant_read_only`, 반영 전에는 `_EYE3` 없음),
skip 0개, 1.60초, 종료 코드 1.

### T013 — 패치 반영

- `e06-rotation-check.patch` SHA-256: `e6f0577882a8e165b479c36ca017cb6cf229ef26688b8f47dedd247def2a8e7a` (research R1 및 preflight와 일치).
- `git apply --check -p2`와 `git apply -p2` 성공.
- 반영 후 `core/motionlab_core/transforms.py`의 Git blob 해시는 `ae1012411ece3de25289b6b5bab835a97e77af8e`로 패치의 대상 blob 접두사와 일치한다. 8줄 추가, 2줄 삭제.

### T014 — 반영 후 시험 및 변경 전후 비교

```bash
PY=/home/seolj/miniforge3/envs/motionlab/bin/python
$PY -m pytest -rs --motionlab-record-dir=runs/perf/phase4-e06-20261218/pytest \
  tests/unit/test_rotation_validity.py tests/unit/test_transforms.py \
  tests/integration/test_kinematics.py
$PY tests/perf/prepare.py --batch phase4-e06-diagnostics-20261218 --base 3dc47cc --candidate WORKTREE
$PY tests/perf/compare.py --batch phase4-e06-diagnostics-20261218 --diagnostics
```

신규 24개와 기존 195개, 총 219개 통과, 실패·오류·skip 0개, 8.12초, 종료 코드 0.
세션 기록은 `runs/perf/phase4-e06-20261218/pytest/20261218T084520Z-80973b/summary.csv`에 있다.
기록상 경과 시간 8.165초, CPU user 7.33초 및 system 2.08초, peak RSS 589.191 MiB이다.

최초 prepare는 pytest 기록으로 이미 생성된 배치 디렉터리와 충돌해 종료 코드 1로 끝났다.
새 배치 ID로 prepare 및 진단 비교를 실행하여 종료 코드 0을 확인했다.
`runs/perf/phase4-e06-diagnostics-20261218/compare-diagnostics.json`에서 회전 행렬 판정·Quaternion 변환·FK,
충돌 및 Pose 오차 모두 차이 0건이다.
`sources.json`의 양쪽 Core·설정·Menagerie 파일 69개 해시 중 차이는 `collision.py`와 `transforms.py` 두 개다.
성능 판정은 Phase 7에서 진행한다.

T012–T014 완료.

## Phase 5 — E08-A 공유 Pose 오차 계산 (T015–T019)

- 확인일: 2026-12-18 (KST).
- 기준: `3dc47cc7176bed7199d2fe15bbf565b30f7e3571`. E05+E06 반영 후 HEAD: `b6287658a`.
- 요구: spec FR-010–FR-013, contracts/internal-equivalence.md §E08-A.
- Ubuntu 환경은 preflight와 같다(Python 3.14.8, MuJoCo 3.17.0, NumPy 2.4.6, SciPy 1.18.1). Menagerie 커밋 `8161bba264d7fa7c99ca301e91e7fb44737676ad`.

### T015–T016 — 반영 전 신규 시험

손 계산 Hamilton 곱·해석 위치 거리와 회전각, 독립 SciPy Rotation, 공개 검사 계약을 기준으로 시험했다.
고정 seed 20261218의 Pose 200쌍과 실제 TCP Pose를 포함한다.
Quaternion norm 경계는 문턱 및 그 양쪽에서 표현 가능한 float64 값으로 확인한다.

```bash
PY=/home/seolj/miniforge3/envs/motionlab/bin/python
$PY -m pytest -q tests/unit/test_pose_error_paths.py \
  tests/integration/test_replay_physics.py::test_shared_pose_error_every_step_and_record
```

신규 38개 수집, 1개 통과, 37개 예상 실패(`_pose_error_poses` 미정의), skip 0개, 1.89초, 종료 코드 1.
Hamilton 곱 시험은 반영 전에 통과했다.

### T017–T018 — 공유 계산식 반영

- `transforms.py`에 `_hamilton`, `_pose_error_values`, `_pose_error_poses`를 추가했다.
  공개 함수의 기존 검사를 유지하고 Hamilton 곱과 Pose 오차의 계산식을 공유한다.
  내부 경로는 정확한 Pose 타입에서 유한성·norm을 같은 순서로 확인한다. 위반 시 기존 검사 함수의 오류를 사용한다.
- `replay.py`의 import와 물리 step의 Pose 오차 호출을 변경했다.
- E08-A는 research R3에 정의한 공유 산술 설계로 구현했다.

### T019 — 반영 후 시험 및 변경 전후 비교

```bash
PY=/home/seolj/miniforge3/envs/motionlab/bin/python
$PY -m pytest -rs --motionlab-record-dir=runs/perf/phase5-e08a-20261218/pytest \
  tests/unit/test_pose_error_paths.py tests/unit/test_transforms.py \
  tests/integration/test_replay_physics.py tests/integration/test_replay_records.py
$PY tests/perf/prepare.py --batch phase5-e08a-equivalence-20261218 --base 3dc47cc --candidate WORKTREE
$PY tests/perf/compare.py --batch phase5-e08a-equivalence-20261218 --diagnostics --replays
```

최초 반영 후 시험은 149개 통과, 1개 실패, 9.57초, 종료 코드 1.
신규 통합 시험에서 승인 경로의 시간표 설정이 누락되어 `INVALID_CONFIG`가 발생했다.
기존 승인 시간표 규칙(`RULE`)을 시험 설정에 전달한 뒤 같은 시험 묶음을 다시 실행했다.

최종 결과는 신규 38개와 기존 112개, 총 150개 통과, 실패·오류·skip 0개, 12.90초, 종료 코드 0.
세션 기록은 `runs/perf/phase5-e08a-20261218/pytest/20261218T085034Z-ea28b9/summary.csv`에 있다.
기록상 경과 시간 12.971초, CPU user 13.40초 및 system 1.28초, peak RSS 295.797 MiB이다.
승인 Free 경로의 물리 실행에서 매 step 공개·내부 오차와 기록된 표본의 오차가 비트 단위 일치했다.

`runs/perf/phase5-e08a-equivalence-20261218/compare-diagnostics.json`에서 공개 Pose 오차 219사례,
충돌 및 회전·FK 진단 모두 차이 0건이다. 비교 도구는 float64 값을 바이트 표현으로 대조한다.
`compare-replays.json`의 기구학 6조건 및 물리 5조건도 정규화 기록 차이 0건, 종료 코드 0이다.

| 물리 조건 | step | 양쪽 판정 | 차이 |
| --- | ---: | --- | ---: |
| W-P-FREE, C-P-FREE | 1,855 | PASS | 0 |
| W-P-BOX | 2,647 | PASS | 0 |
| W-P-CYL, C-P-CYL | 3,957 | PASS | 0 |

`sources.json`의 양쪽 Core·설정·Menagerie 파일 69개 해시 중 차이는
`collision.py`, `transforms.py`, `replay.py` 세 개다.
통합 회귀·Benchmark·Windows 검증은 Phase 6, 성능 판정은 Phase 7에서 진행한다.

T015–T019 완료.
