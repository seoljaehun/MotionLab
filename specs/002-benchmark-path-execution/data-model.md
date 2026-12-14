# Data Model: Benchmark 및 경로 실행 (benchmark-path-execution)

**Date**: 2026-12-14 | **Spec**: [spec.md](spec.md) | **Research**: [research.md](research.md)

이 문서는 `docs/architecture.md §위험과 미결정`의 **재생 입력과 결과** 계약의 문서 정본이다. 코드 정본은 1단계와 같은
`core/motionlab_core/contracts.py` 한 곳이다(research R11). 1단계 형식(`specs/001-core-foundation/data-model.md`)의 식별자, `JointState`,
`Pose`, `Verdict`, `StateCheckResult`, `Contact`, 오류 규칙은 다시 정의하지 않고 그대로 쓴다. 공통 규칙(불변 데이터, `float64`,
관절 순서 J1→J6, 내부 SI 단위)도 1단계와 같다.

Benchmark 변환·재검증 기록은 Core 계약이 아니며 `benchmark/` 쪽 형식이다(§Benchmark 추적 기록).

## 재생 입력

### JointPath (경로)

| 필드 | 타입 | 필수 | 검증 |
| --- | --- | --- | --- |
| `path_id` | str | 예 | `[a-z0-9_-]{1,64}` |
| `model_id`, `scene_id` | 식별자 | 예 | 실행할 시뮬레이션의 장면과 다르면 `MODEL_SCENE_MISMATCH` |
| `waypoints` | N×6 실수 [rad] | 예 | N ≥ 2(아니면 `INVALID_PATH`), 각 행 길이 6(`DIMENSION_MISMATCH`), 유한값(`NON_FINITE`), 관절 한계 안(`OUT_OF_RANGE`) |
| `times` | N 실수 [s] | 아니오 | 있으면 `times[0] = 0`, 유한값, 엄격히 증가. 위반은 `INVALID_TIMING`. 없으면 시간표 규칙으로 만든다 |
| `provenance` | PathProvenance | 예 | 아래 |
| `purpose` | enum `normal` · `expected_collision` · `test` | 예 | 시험에서 쓰는 용도 |

오류 위치(`CoreError`의 필드 경로)는 `waypoints[i]`·`waypoints[i][j]`·`times[i]` 형식이다.

### PathProvenance

| 필드 | 타입 | 비고 |
| --- | --- | --- |
| `kind` | enum `benchmark_direct` · `hand_authored` · `test_fixture` · `user_provided` | research R5 |
| `source_case` | str 또는 없음 | `benchmark_direct`·`hand_authored`면 원본 사례 ID(예: `DEV-OBS-BOX-simple`) |
| `author` | str | 작성자 |
| `created_on` | 날짜 | ISO 8601 |
| `basis` | enum `benchmark_expectation` · `user_approval` · `analytic` | 기대 판정의 독립 근거(research R14) |
| `approval` | PathApproval 또는 없음 | `basis = user_approval`이면 필수. 다만 원본 사례와 일치하는 `trace_ref`를 가진 `benchmark_direct`·`hand_authored` 정상 후보는 승인 없이 기구학 재검증할 수 있다. 이 후보의 물리 합격 판정은 `NOT_EVALUATED`이며 합격 시험에서 제외한다 |
| `trace_ref` | str 또는 없음 | Benchmark 추적 기록 참조 `<저장소 루트 기준 파일 경로>#<case_id>`(예: `benchmark/e01_v6/revalidation.csv#DEV-OBS-BOX-simple`). `source_case`가 있으면 필수이고 `#` 뒤가 `source_case`와 같아야 한다. Core는 이 문자열을 기록에 옮기기만 하고 파일을 읽지 않는다 |

### PathApproval

`approved_by`(str), `approved_on`(날짜), `scope`(str, 승인 범위), `revalidation_ref`(승인 때 확인한 재검증 기록의 경로와 RunId),
`min_distance_m`(승인 때 확인한 기준 거리. research R13의 고정 쌍을 제외하며 `min_clearance_m` 이상이어야 승인 후보).
경로 전체 최소 거리와 그 형상 쌍은 재검증·승인 자료에 기록한다(2026-12-14 사용자 승인).
승인 자료의 구성은 research R5를 따른다.

### TimetableRule

| 필드 | 타입 | 검증 |
| --- | --- | --- |
| `rule` | enum `constant_joint_speed` | 그 밖의 값은 `INVALID_CONFIG` |
| `max_joint_speed_rad_s` | 실수 > 0 | |
| `min_segment_s` | 실수 > 0 | |

시간 정보가 없는 경로에 규칙이 지정되지 않으면 `INVALID_CONFIG`다(spec Edge Cases).

### Timetable

| 필드 | 타입 | 비고 |
| --- | --- | --- |
| `times` | N 실수 [s] | waypoint별 시간. `times[0] = 0` |
| `source` | enum `path` · `rule` | 경로가 직접 줬는지, 규칙으로 만들었는지 |
| `rule` | TimetableRule 또는 없음 | `source = rule`일 때 적용한 규칙과 값 |
| `interpolation` | `"joint_linear"` | 구간 안 참조 생성 방식(research R6) |
| `duration_s` | 실수 | `times[-1]` |

참조 `q_ref(t)`는 `t ∈ [times[i], times[i+1]]`에서 `waypoints[i]`와 `waypoints[i+1]`의 선형 보간이고, `t > duration_s`이면 마지막 waypoint다.

## 실행

### ReplayMode

`KINEMATIC`(기구학적 재생) | `PHYSICS`(물리 기반 실행).

### ExecutionStatus

| 상태 | 뜻 |
| --- | --- |
| `READY` | 만들어졌고 아직 시작하지 않음 |
| `RUNNING` | 진행 중(연속 실행) |
| `PAUSED` | 일시정지. 진행 위치·시뮬레이션 시간·관절 상태 유지 |
| `COMPLETED` | 끝까지 진행함(판정은 결과에 따로 있음) |
| `STOPPED` | 끝까지 가지 못하고 멈춤. `stop_reason`이 있음 |

| 동작 | `READY` | `RUNNING` | `PAUSED` | `COMPLETED`·`STOPPED` |
| --- | --- | --- | --- | --- |
| `start()` 연속 실행 | `RUNNING` | `INVALID_STATE` | `INVALID_STATE` | `INVALID_STATE` |
| `advance(n)` 동기 진행 | 진행 후 `PAUSED` 또는 종료 상태 | `INVALID_STATE` | 진행 후 `PAUSED` 또는 종료 상태 | `INVALID_STATE` |
| `pause()` | `PAUSED` | `PAUSED`(현재 tick 뒤) | 변화 없음 | `INVALID_STATE` |
| `resume()` | `INVALID_STATE` | `INVALID_STATE` | `RUNNING` | `INVALID_STATE` |
| `stop()` | `STOPPED`(`USER_STOP`) | `STOPPED`(`USER_STOP`) | `STOPPED`(`USER_STOP`) | 변화 없음 |
| 시뮬레이션 `reset()` | `STOPPED`(`RESET`) 뒤 reset | 같음 | 같음 | reset만 |
| 새 실행(모드 무관) 만들기 | `INVALID_STATE` | `INVALID_STATE` | `INVALID_STATE` | 허용 |

진행 단위(tick)는 `KINEMATIC`에서 표본 1개, `PHYSICS`에서 물리 step 1개다. 제어는 tick 사이에서만 적용된다(research R10).

### StopReason

`USER_STOP` · `RESET` · `CLOSED`(시뮬레이션 `close()`) · `FORBIDDEN_CONTACT`(물리 기반 실행만) · `NUMERICAL_ERROR`(물리 기반 실행만) · `ERROR`(그 밖의 예외. 오류 code를 함께 남김).

spec FR-023의 결과 판정 "중단"은 다음과 같이 나타난다. 어느 경우든 유효·합격으로 보고하지 않는다.

| 위치 | 기구학적 재생 | 물리 기반 실행 |
| --- | --- | --- |
| 실행 상태 `status` | `STOPPED` | `STOPPED` |
| 중단 사유 | `stop_reason` | `stop_reason` |
| 결과 판정 | `verdict = INCOMPLETE` | `acceptance = FAIL`(`NOT_COMPLETED` 포함). 정상 경로가 아니거나 사용자 승인을 기다리는 후보는 `NOT_EVALUATED` |
| 기록 `summary.csv` | `status = stopped`, `stop_reason` | `status = stopped`, `stop_reason` |

## 재생 결과

### 공통

| 필드 | 내용 |
| --- | --- |
| `path_id`, `model_id`, `scene_id`, `mode` | 입력 식별 |
| `timetable` | 적용한 Timetable |
| `status` | `COMPLETED` 또는 `STOPPED` |
| `stop_reason` | `STOPPED`일 때 StopReason과 메시지 |
| `policy` | 적용한 충돌 정책 값(1단계 `StateCheckResult.policy`와 같은 형식) |

### KinematicSample

| 필드 | 내용 |
| --- | --- |
| `index` | 경로 전체에서의 표본 번호(0부터) |
| `segment` | 구간 번호 `i`(waypoint `i → i+1`) |
| `s` | 구간 안 보간 비율 `[0, 1]` |
| `path_time_s` | `times[i] + s · (times[i+1] − times[i])` |
| `joint_positions` | 적용한 관절 상태 [rad] |
| `tcp_pose` | 1단계 `Pose` |
| `check` | 1단계 `StateCheckResult` |

### KinematicReplayResult

공통 필드에 더해:

| 필드 | 내용 |
| --- | --- |
| `verdict` | 경로 판정. `STOPPED`면 판정은 `INCOMPLETE`다(중단은 유효가 아님) |
| `segments` | 구간별 `(segment, verdict, sample_count, checked_count, incomplete_reason)` |
| `samples` | KinematicSample 전부(검사한 순서) |
| `first_invalid` | 첫 무효 표본의 `index`·`segment`·`s`·`path_time_s`와 그 `StateCheckResult.violations` |
| `invalid_indices` | 무효 표본 번호 전부 |
| `sample_policy` | `interpolation = "joint_linear"`, `max_joint_step`, `max_samples` |

판정 합치기: 표본 → 구간 → 경로 순으로, `INVALID`가 하나라도 있으면 `INVALID`, 아니면 `INCOMPLETE`가 하나라도 있으면 `INCOMPLETE`,
아니면 `VALID`(research R8). 시뮬레이션 시간은 바뀌지 않는다.

### PhysicsSample

| 필드 | 내용 |
| --- | --- |
| `step` | 실행 시작 뒤 물리 step 수 |
| `sim_time_s` | 시뮬레이션 시간 |
| `ref_positions` | 참조 관절 상태 `q_ref(t)` [rad] |
| `positions`, `velocities` | 실제 관절 상태 [rad], [rad/s] |
| `joint_error` | `positions − ref_positions` [rad] |
| `ref_tcp`, `tcp` | 참조·실제 TCP `Pose` |
| `tcp_position_error_m`, `tcp_rotation_error_rad` | 1단계 `pose_error(ref_tcp, tcp)` |

### ForbiddenContact

`sim_time_s`, `step`, 1단계 `Contact`(형상쌍, 범주, 위치, 법선, 힘, 거리).

### PhysicsExecutionResult

공통 필드에 더해:

| 필드 | 내용 |
| --- | --- |
| `samples` | 기록 시점의 PhysicsSample(`record_every_steps`마다, 마지막 step 포함) |
| `steps_completed`, `sim_time_end_s` | 진행한 step 수, 마지막 시뮬레이션 시간 |
| `settle_s` | 적용한 마무리 구간 |
| `forbidden_contacts` | ForbiddenContact 목록(처음 하나에서 중단하므로 0개 또는 1개) |
| `tracking_summary` | 관절별 최대 절대 오차, 관절별 RMS, TCP 위치·방향 최대 오차(매 step 값으로 계산, 판정에 쓰지 않음) |
| `final_error` | 마지막 실제 관절 상태 − 마지막 waypoint, 관절별 [rad] |
| `final_reach_tolerance_rad` | 적용한 허용차 |
| `acceptance` | `PASS` · `FAIL` · `NOT_EVALUATED` |
| `acceptance_reasons` | `FAIL`이면 `NOT_COMPLETED`·`FORBIDDEN_CONTACT`·`FINAL_REACH_EXCEEDED` 중 해당하는 것 전부 |

물리 합격 판정 대상인 정상 경로에서 `acceptance`: `PASS` ⇔ `status = COMPLETED` ∧ 금지 접촉 0개 ∧ `max_j |final_error_j| ≤ final_reach_tolerance_rad`(spec FR-019).
경로 `purpose`가 `normal`이 아니면 `NOT_EVALUATED`다.

## 오류 (1단계 표에 추가)

| code | 뜻 |
| --- | --- |
| `INVALID_PATH` | 경로 구조 위반(waypoint 2개 미만, 알 수 없는 키, 빠진 필수 필드, 잘못된 provenance) |
| `INVALID_TIMING` | 경로 시간 정보 위반(첫 시간이 0이 아님, 음수, 비유한, 엄격히 증가하지 않음, 길이가 waypoint 수와 다름) |
| `INVALID_START_STATE` | 물리 기반 실행의 첫 waypoint가 단일 상태 판정에서 `VALID`가 아님 |

차원·비유한·한계·모델·장면 불일치는 1단계 code(`DIMENSION_MISMATCH`, `NON_FINITE`, `OUT_OF_RANGE`, `MODEL_SCENE_MISMATCH`)를 쓴다.
시간표 규칙 누락과 잘못된 실행 설정은 `INVALID_CONFIG`, 실행 중 모드 전환·새 실행 요청은 `INVALID_STATE`다.

## Benchmark 추적 기록

`benchmark/` 쪽 형식이다. 파일 형식은 [contracts/benchmark-trace.md](contracts/benchmark-trace.md)에 둔다.

### SourceDataset

`dataset_id`(`E1-fixture-v6.0`), `manifest_path`(저장소 루트 기준 상대 경로), `manifest_sha256`, `manifest_schema`, `projection_rule`
(공개 필드 목록 버전), `read_at_utc`.

### ConvertedCase

| 필드 | 내용 |
| --- | --- |
| `case_id` | 원본 `scene_id` 또는 `case_id` 그대로 |
| `kind` | `performance` · `functional` |
| `source` | 원본 파일 경로와 SHA-256, `scene_hash`·`start_hash`·`goal_hash`(있을 때), 원본 `model_id`·`collision_policy_id` |
| `original_type` | 성능 사례 `evaluation_type`, 기능 사례 `family` |
| `scene_file` | 변환한 장면 정의 파일(`benchmark/e01_v6/scenes/<name>.yaml`) |
| `q_start`, `q_goal`, `q_extra` | 변환한 관절 상태(`q_extra`는 `q_rad`·`bracket`) |
| `original_expectation` | 원본 기대 결과의 공개 필드(research R3 표) |
| `conversion_basis` | 적용한 변환 규칙 버전과 확인 항목(베이스 원통·로봇 형상 대조 결과) |

### RevalidationRecord

| 필드 | 내용 |
| --- | --- |
| `case_id` | ConvertedCase와 1:1 |
| `source_dataset`, `source_sha256` | 원본 데이터셋 ID와 원본 파일 SHA-256(spec SC-002의 원본 식별자·버전·SHA) |
| `core_model_id`, `core_scene_id`, `collision_policy`, `scene_schema` | 적용한 Core 기준 식별자(정책 버전과 정책 파일 SHA-256) |
| `start_check`, `goal_check`, `direct_check`, `extra_checks` | 판정 요약(verdict, 최소 거리 쌍, 첫 무효 표본, 오류 code) |
| `comparison` | `MATCH` · `MISMATCH` · `EXCLUDED` · `INCOMPLETE` |
| `reason_code`, `reason`, `difference` | `MATCH`가 아니면 필수. 예: `POLICY_THRESHOLD_DIFFERS`, `ENDPOINT_INVALID_UNDER_CORE_MARGIN`, `BASE_PROXY_MISMATCH`, `MODEL_GEOMETRY_MISMATCH`, `UNSUPPORTED_SHAPE`, `SOURCE_HASH_MISMATCH`, `SOURCE_MISSING`, `CORE_CHECK_INCOMPLETE`. 상태를 정하는 순서는 research R3 |
| `uses` | `normal_state` · `expected_collision` · `near` · `error` · `normal_replay_candidate` 중 해당하는 것(spec FR-006). `MISMATCH`·`EXCLUDED`·`INCOMPLETE`는 빈 목록 |
| `run_id` | 재검증 실행의 RunId |

판독 실패 처리(research R1): manifest 누락·해시 불일치는 변환 전체를 오류로 끝내고 기록을 쓰지 않는다. 개별 원본 파일 누락·해시
불일치는 그 사례만 `EXCLUDED`(`SOURCE_MISSING`·`SOURCE_HASH_MISMATCH`)로 기록하고, `scene_file`과 판정 요약은 비운다.

용도(`uses`)는 `comparison = MATCH`인 사례에만 사례 종류에 따라 붙는다(spec FR-006).

| 사례 종류 | `uses` |
| --- | --- |
| 성능 사례(DEV) | `normal_state`. 직접 구간이 `VALID`이면 `normal_replay_candidate`도 |
| `EDGE-HIT-*` | `expected_collision` |
| `NEAR-CONTACT-*` | `near` |
| `INVALID-START/GOAL-bounds`, `INVALID-START/GOAL-collision` | `error` |

`normal_replay_candidate`는 `comparison = MATCH`이고 직접 구간이 `VALID`인 성능 사례에만 붙는다. 정상 재생 경로로 쓰려면 경로 승인이
추가로 필요하다(§PathProvenance).
