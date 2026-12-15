# Data Model: Windows 연동 및 완료 검증 (windows-integration)

**Date**: 2026-12-15 | 메시지 형식: [contracts/protocol.md](contracts/protocol.md)

1단계(`specs/001-core-foundation/data-model.md`)와 2단계(`specs/002-benchmark-path-execution/data-model.md`)의 타입을 그대로 쓰고 아래를 더한다.
내부와 통신의 단위는 SI와 rad이며, 화면 단위 변환은 Windows 앱의 표시·입력 경계에서만 한다(`docs/architecture.md §구성요소 간 약속`).

## Core에 더하는 타입

### ExecutionObservation (`motionlab_core.contracts`)

`PathExecution.observation()`이 돌려주는, 마지막으로 끝난 tick의 값 묶음이다. 첫 tick 전에는 `None`이다.

| 필드 | 타입 | 내용 |
| --- | --- | --- |
| `tick`, `total_ticks` | int | 끝난 tick, 전체 tick |
| `path_time_s` | 실수 | 기구학: 표본의 경로 시간. 물리: `min(tick · timestep, duration_s)` |
| `sim_time_s` | 실수 | 그 tick 뒤의 시뮬레이션 시간 |
| `positions`, `velocities` | 6 실수 | 적용한(기구학) 또는 실제(물리) 관절 상태 |
| `ref_positions`, `joint_error`, `ref_tcp`, `tcp_position_error_m`, `tcp_rotation_error_rad` | 2단계 PhysicsSample과 같음 | 물리 기반 실행만. 기구학은 `None` |
| `check` | StateCheckResult 또는 `None` | 기구학은 그 표본의 판정. 물리는 `None` |

## 서비스

### ServiceConfig

[contracts/service.md](contracts/service.md) §서비스 설정.

### CatalogScene

| 필드 | 내용 |
| --- | --- |
| `key` | 목록 안에서 유일한 이름. 준비된 장면은 `scene/<name>`, Benchmark는 `case/<case_id>` |
| `title`, `source` | 표시 이름, `scenes` 또는 `benchmark` |
| `scene_id` | 파일을 읽어 계산한 장면 ID. 읽지 못하면 없음 |
| `error` | 읽기·검증 오류(code, 이유). 있으면 선택할 수 없고, 요청하면 이 code와 이유로 거절한다. 이름을 읽지 못하면 `key`는 `file/<파일 이름>`이다 |
| `benchmark` | Benchmark일 때만: `comparison`, `reason_code`, `reason`, `uses`, `q_start`, `q_goal`(`benchmark/e01_v6/cases.yaml`, `revalidation.csv`의 값 그대로) |
| `path_ids` | `scene_id`가 같은 경로들. 비어 있을 수 있다 |

### CatalogPath

`path_id`, `scene_id`, `purpose`, `kind`, `approved`(승인 기록이 있음), `source_case`, `waypoint_count`, `error`. `path_id`가 겹치면 모두 `error`(`INVALID_PATH`)로 표시하고
쓰지 않는다. `path_id`를 읽지 못하면 `file/<파일 이름>`으로 표시한다. `error`가 있는 경로를 시작하라고 요청하면 그 code와 이유로 거절한다.

### SessionState

Core 세션의 현재 값이다. 세션은 프로세스마다 하나다.

| 필드 | 내용 |
| --- | --- |
| `scene_key` | 마지막으로 고른 CatalogScene의 `key` |
| `scene` | 현재 SceneDefinition과 `scene_id` |
| `edited` | 현재 장면이 목록의 원래 정의와 다르면 `true` |
| `execution` | 현재 또는 마지막 실행의 ExecutionInfo. 없으면 `None`. 장면을 바꾸거나 편집하면 `None` |
| `last_result` | 마지막으로 끝난 실행의 ExecutionResult. 장면을 바꾸거나 편집하면 `None` |

### StateSnapshot

한 시점의 상태다. 모든 값이 같은 관절 상태에서 나온다(spec FR-009).

| 필드 | 내용 |
| --- | --- |
| `seq` | 서버 프로세스 안에서 1부터 늘어나는 정수. 앱은 같은 연결에서 표시한 것보다 작거나 같은 값을 버린다. 새 연결을 확인하면 기준을 지운다(Core를 다시 시작하면 1부터 시작하므로) |
| `captured_at` | Core의 UTC 시각(ISO 8601) |
| `model_id`, `scene_id` | 식별자 |
| `sim_time_s` | 시뮬레이션 시간 |
| `positions`, `velocities` | 관절 상태 |
| `tcp` | `position`, `quaternion`, `rpy`(고정축 X→Y→Z, rad. Core가 계산) |
| `check` | `verdict`, `violations`, `min_distance`(PairDistance의 `geom1`, `geom2`, `category`, `distance`), `incomplete_reason` |
| `execution` | ExecutionInfo 또는 `None` |

실행 중에는 `observation()`의 관절 상태로, 그 밖에는 세션 잠금 안에서 읽은 관절 상태로 만든다. `check`가 관찰 값에 없으면 같은 관절각으로
1단계 단일 상태 판정을 한다. 실행을 시작했지만 첫 tick이 끝나지 않아 `observation()`이 `None`이면 세션 잠금 안에서 읽은 관절 상태를 쓰고, `execution`의 `tick`과
`path_time_s`는 0, 참조와 오차 값은 없음으로 둔다.

### ExecutionInfo

`run_id`, `path_id`, `mode`, `status`(2단계 ExecutionStatus), `stop_reason`, `pause_cause`(`USER` · `CONNECTION_LOST` 또는 없음), `tick`, `total_ticks`, `path_time_s`,
`duration_s`, 물리 기반 실행이면 `ref_positions`, `joint_error`, `ref_tcp_position`, `tcp_position_error_m`.

### ExecutionResult

화면에 보일 결과 요약이다. 값은 2단계 결과 타입에서 옮긴다.

| 필드 | 내용 |
| --- | --- |
| 공통 | `run_id`, `path_id`, `scene_id`, `mode`, `status`, `stop_reason`, `stop_message`, `error_code` |
| 기구학 | `verdict`, `sample_count`, `invalid_count`, `first_invalid`(`index`, `segment`, `s`, `path_time_s`, `violations`) |
| 물리 | `acceptance`, `acceptance_reasons`, `final_error_max_rad`, `final_reach_tolerance_rad`, `forbidden_contact`(`geom1`, `geom2`, `sim_time_s`) 또는 `None`, `max_joint_error_rad` |
| 기록 | `record_dir`, `record_error`(쓰지 못했으면 code와 이유). `record_error`가 있으면 화면은 성공으로 표시하지 않는다 |

`outcome`은 화면이 구분해 표시할 값이며 Core가 정한다. 위에서부터 처음 맞는 것을 쓴다.

| 조건 | `outcome` |
| --- | --- |
| `record_error`가 있음 | `RECORD_FAILED` |
| `status = STOPPED` | `STOPPED` |
| 기구학 `verdict` | `VALID` · `INVALID` · `INCOMPLETE` |
| 물리 `acceptance` | `PASS` · `FAIL` · `NOT_EVALUATED` |

## 연결

### ServerConnection (Core)

`WAITING_HELLO` → `WAITING_READY` → `ACTIVE` → `CLOSED`. `hello`와 `ready`를 `timeout_s` 안에 받지 못하면 닫는다. 단, `WAITING_READY`에서는 모델을 받고 읽는
시간이 필요하므로 앱의 `ping`도 수신으로 본다. 다른 `client_id`의 연결이 이미 있으면 `hello` 뒤에
`CHECKING_ACTIVE`에서 기존 연결의 생존 확인을 기다리고, 결과에 따라 `CLOSED`(`BUSY`)나 `WAITING_READY`가 된다(research R8). 확인 중에 온 세 번째 연결은 바로
`BUSY`다. `ACTIVE`가 아닐 때 온 명령은 `NOT_READY`로 거절한다.

단절은 `ACTIVE`에서 `CLOSED`가 되는 모든 경우(앱 종료, TCP 오류, 수신·전송 시간 초과, 프레임 길이 오류, 연결 교체)다. 이때 실행이 `RUNNING`이면 세션이 `pause()`하고 `pause_cause`를
`CONNECTION_LOST`로 둔다(spec FR-026).

### ViewerConnection (Windows)

| 상태 | 뜻 | 조작 명령 | 다음 |
| --- | --- | --- | --- |
| `DISCONNECTED` | 연결 안 됨. 자동 재시도 중인지 함께 표시 | 막음 | `CONNECTING` |
| `CONNECTING` | 연결·확인·모델 로딩 중 | 막음 | `LIVE`, `LOST`, `REJECTED` |
| `LIVE` | 일치를 확인했고 상태를 받는 중 | 허용 | `LOST`, `MISMATCH` |
| `LOST` | 끊김(Core에서 잘못된 메시지를 받아 앱이 끊은 경우 포함). 마지막 정상 상태를 시각과 함께 "현재 아님"으로 표시 | 막음 | `CONNECTING` |
| `REJECTED` | `BUSY`·`PROTOCOL_MISMATCH`·`MODEL_MISMATCH`, 받은 모델을 읽지 못함(읽지 못한 항목과 이유 표시), 또는 연결을 확인하던 중의 통신 형식 오류(`MALFORMED_MESSAGE`). 자동 재시도 멈춤 | 막음 | 사용자가 시도하면 `CONNECTING` |
| `MISMATCH` | 장면 ID 또는 TCP 표시 검사가 어긋남 | 막음 | 장면을 다시 받아 맞으면 `LIVE`, 사용자가 시도하면 `CONNECTING` |

`LIVE`가 되는 조건: `welcome`을 받고, 기본 모델 SHA-256이 맞고, 장면과 첫 상태의 ID가 맞고, TCP 표시 검사를 통과함(R4).
새 장면 메시지보다 그 장면의 상태가 먼저 올 수는 없다(protocol §순서). 그래도 ID가 다르면 `MISMATCH`다. 비교는
`snapshot`을 받을 때 마지막으로 받은 `scene`과 하므로, 새 `scene`을 받고 첫 상태를 기다리는 동안은 `MISMATCH`가 아니다.

## 오류

Core의 1·2단계 `ErrorCode`를 그대로 쓴다. 통신에서만 생기는 code는 `motionlab_protocol`에 정의한다.

| code | 뜻 |
| --- | --- |
| `MALFORMED_MESSAGE` | 프레임·JSON·필드 형식이 잘못됨 |
| `UNKNOWN_COMMAND` | 모르는 명령 이름 |
| `STALE_COMMAND` | 처리한 ID보다 작고 보관한 응답도 없는 명령 |
| `NOT_READY` | 연결 확인이 끝나기 전의 명령 |
| `PROTOCOL_MISMATCH` | 통신 형식 버전이 다름 |
| `MODEL_MISMATCH` | 모델 ID, 기본 모델 해시, MuJoCo 버전 중 하나가 다름 |
| `BUSY` | 다른 앱이 연결돼 있음 |
| `NOT_FOUND` | 목록에 없는 장면·경로·장애물 |
| `INTERNAL_ERROR` | 예상하지 못한 서버 오류. 자세한 내용은 Core 로그에 남김 |

앱이 스스로 만드는 표시 상태: 통신 단절(`LOST`), 모델 읽기 실패(`REJECTED`), 장면 불일치(`MISMATCH`).
