# Contract: Ubuntu–Windows 통신

`docs/architecture.md §위험과 미결정`의 Ubuntu–Windows 통신 계약이다. 코드 정의는 `core/motionlab_protocol/` 한 곳이며 양쪽이 import한다(research R3).
데이터 타입은 [data-model.md](../data-model.md)와 1·2단계 data-model을 따른다.

**프로토콜 버전**: `1`(정수). 메시지나 필드의 뜻이 바뀌면 올린다. 양쪽 버전이 다르면 연결하지 않는다.

## 연결

- Core가 `127.0.0.1:<port>`에서 기다리고 앱이 연결한다. 다른 주소에는 열지 않는다(spec FR-006).
- 활성 연결은 하나다. 같은 `client_id`의 새 연결은 이전 연결을 대신한다.
- 다른 `client_id`의 두 번째 연결이 오면 Core가 기존 연결에 `ping`을 보낸다. 그 뒤 기존 연결에서 바이트가 오면 새 연결을 `reject(BUSY)` 뒤 닫고, `timeout_s` 동안 오지
  않으면 기존 연결을 단절(`TIMEOUT`)로 처리하고 새 연결을 받는다. 확인하는 동안 새 연결에 `heartbeat_s`마다 `ping`을 보낸다.

## 프레임

```text
uint32 BE  json_length     1 ≤ 값 ≤ 4 MiB
uint32 BE  blob_length     0 ≤ 값 ≤ 128 MiB
bytes      json            UTF-8 JSON 객체 하나. NaN·Infinity 금지
bytes      blob            model 메시지만 사용
```

- 한 번에 읽은 바이트가 프레임 일부이거나 여러 개일 수 있다. 다 모일 때까지 기다린다.
- 길이가 범위를 벗어나면 다음 프레임의 시작을 알 수 없으므로 `error(MALFORMED_MESSAGE)`를 보내고 연결을 닫는다(단절 사유 `PROTOCOL_ERROR`).
- 길이는 맞지만 JSON이나 필드가 잘못됐거나 모르는 `type`이면 형식 오류다. Core는 `ACTIVE`에서는 `MALFORMED_MESSAGE`로 응답하고 연결을 유지하며 상태를 바꾸지 않는다.
  `ACTIVE`가 되기 전이면 `reject(MALFORMED_MESSAGE)` 뒤 닫는다.
- 앱은 Core에서 길이 오류나 형식 오류를 받으면 그 메시지를 화면에 반영하지 않고 연결을 닫는다. 일부만 반영한 상태를 정상으로 보이지 않기 위해서다. `LIVE`나 `MISMATCH`였으면 `LOST`가 되어
  자동으로 다시 연결하고, 연결을 확인하던 중이었으면 `REJECTED`가 되어 자동 재시도를 멈춘다. 두 경우 모두 "통신 형식 오류"로 표시하며 버전이 다른 경우와 구분한다.
- 모든 메시지는 문자열 `type`을 가진다. 실수는 `float64`를 그대로 복원하는 표기로 쓴다.

## 메시지

| `type` | 방향 | 필드 |
| --- | --- | --- |
| `hello` | 앱 → Core | `protocol`, `client_id`, `mujoco_version`, `model_sha256`(이미 가진 기본 모델. 없으면 `null`) |
| `welcome` | Core → 앱 | `protocol`, `server_id`, `model_id`, `model_sha256`, `model_size`, `mujoco_version`, `timestep_s`, `joint_names`, `joint_ranges`, `heartbeat_s`, `timeout_s`, `tcp_position_tolerance_m`, `tcp_rotation_tolerance_rad`, `catalog`(`scenes`, `paths`) |
| `reject` | Core → 앱 | `code`(`PROTOCOL_MISMATCH` · `MODEL_MISMATCH` · `BUSY` · `MALFORMED_MESSAGE`), `message`, `expected`, `actual`. 보낸 뒤 닫는다 |
| `model` | Core → 앱 | `sha256` + blob(기본 모델 MJB). `hello.model_sha256`이 다를 때만 |
| `ready` | 앱 → Core | `model_id`, `model_sha256`(실제로 읽은 모델의 값) |
| `scene` | Core → 앱 | `scene_key`, `scene_id`, `edited`, `definition`(1단계 장면 정의 필드 + 장애물마다 `orientation_rpy`) |
| `snapshot` | Core → 앱 | StateSnapshot |
| `result` | Core → 앱 | ExecutionResult |
| `command` | 앱 → Core | `id`, `name`, `args` |
| `response` | Core → 앱 | `id`, `status`(`applied` · `rejected`), 거절이면 `code`, `field`, `message`. 적용이면 `seq`(명령을 적용한 뒤 만드는 첫 상태의 `seq`. 전송을 건너뛰면 그보다 큰 `seq`가 대신함) |
| `error` | Core → 앱 | `code`, `message`. 특정 명령에 연결할 수 없는 오류 |
| `ping` | 양쪽 | 없음 |
| `bye` | 양쪽 | `reason`(`APP_CLOSED` · `CORE_SHUTDOWN`). 보낸 뒤 닫는다 |

### 순서

1. `hello` → `welcome`(또는 `reject`) → 필요하면 `model` → `ready`.
2. Core는 `ready`의 값을 확인한다. 다르면 `reject(MODEL_MISMATCH)`다.
3. Core는 `scene`, `result`(마지막 결과가 있으면), 첫 `snapshot`을 차례로 보낸 뒤 명령을 받는다. 다시 연결할 때도 같다(spec FR-028).
4. 명령으로 장면이 바뀌면 새 `scene` → 그 명령의 `response` → 새 장면의 첫 `snapshot` 순서로 보낸다. 앱은 명령의 `scene_id`에 마지막으로 받은 `scene`의 값을 쓰므로,
   응답을 받고 바로 보낸 다음 편집이 옛 장면 ID로 거절되지 않는다. 새 `scene`을 보낸 뒤에는 이전 장면의
   `snapshot`을 보내지 않으며, 편집이 이어지면 중간 장면의 `snapshot`은 건너뛸 수 있다.
5. `response`는 명령을 받은 순서대로 보낸다. 실행이 끝나면 마지막 `snapshot` 뒤에 `result`를 보낸다.

### 상태 전송

- 실행 중에는 초당 `publish_hz`번까지 새 상태만 보낸다. 실행 중이 아니면 상태가 바뀔 때 보낸다.
- 명령을 적용하면 상태가 그대로여도 새 `seq`의 `snapshot`을 하나 보낸다(예: 이미 일시정지한 실행의 `pause`, 끝난 실행의 `stop`). `response.seq`는 이 `snapshot`의 `seq`다.
- 이전 전송이 끝나지 않았으면 쌓지 않고, 끝난 뒤 최신 상태를 만들어 보낸다.
- 화면 반영 시간은 명령을 보낸 때부터 `response.seq` 이상의 상태를 화면에 그린 때까지로 잰다. 거절이면 거절 이유를 그린 때까지다.

## 명령

| `name` | `args` | 적용 조건과 결과 |
| --- | --- | --- |
| `select_scene` | `key` | 진행 중 실행이 없을 때. 목록의 원래 정의로 전환하고 장면 초기 상태가 된다. 같은 `key`를 고르면 편집을 되돌린다 |
| `edit_obstacle` | `scene_id`, `name`, `position`(m), `orientation_rpy`(rad), `size`(m, 1단계 형식) | 진행 중 실행이 없고 `scene_id`가 현재 장면과 같을 때. 관절각은 유지하고 속도와 시뮬레이션 시간은 0(spec FR-016) |
| `set_joints` | `scene_id`, `positions`(rad, 6개) | 진행 중 실행이 없고 `scene_id`가 현재 장면과 같을 때. 속도 0으로 바로 적용하고 시뮬레이션 시간은 그대로 |
| `start` | `path_id`, `mode` | 진행 중 실행이 없고 경로의 장면이 현재 장면과 같을 때. 1배속으로 시작. 물리 기반 실행은 시뮬레이션을 초기화해 시간 0에서 시작하고, 기구학적 재생은 시뮬레이션 시간을 바꾸지 않는다. 거절되면 명령 전 상태 그대로다(research R6) |
| `pause` · `resume` · `stop` | — | 2단계 실행 제어와 같음. 실행을 한 번도 만들지 않았거나 장면을 바꾸거나 편집해 마지막 실행이 없으면 `INVALID_STATE` |
| `reset` | — | 진행 중 실행은 `STOPPED(RESET)`, 현재 장면의 초기 상태로. 편집한 장애물은 유지한다. 편집을 되돌리려면 `select_scene`을 쓴다 |

"진행 중 실행"은 `READY`·`RUNNING`·`PAUSED`다. 거절 code는 1·2단계 code를 그대로 쓴다: 실행 중 편집·새 실행 `INVALID_STATE`, 관절 한계 `OUT_OF_RANGE`,
잘못된 장애물 값 `INVALID_SCENE`, 장면이 다른 경로·장애물 편집·관절 적용 `MODEL_SCENE_MISMATCH`, 목록에 없는 장면·경로·장애물 `NOT_FOUND`, 물리 시작 상태 무효 `INVALID_START_STATE`, 기록 시작 실패
`RECORD_WRITE_FAILED`. 목록에 `error`가 있는 장면·경로를 요청하면 그 `error`의 code와 이유로 거절한다.

### 중복과 순서

`id`는 연결마다 1부터 늘어나는 정수다. Core는 최근 응답 64개를 보관한다. 처리한 `id`가 다시 오면 적용하지 않고 보관한 응답을 다시 보내고, 보관한
응답이 없으면 `STALE_COMMAND`다. 단절 뒤에는 명령을 다시 보내지 않는다.

## 단절

- 양쪽은 마지막 전송 뒤 `heartbeat_s`가 지나면 `ping`을 보낸다. `timeout_s` 동안 아무 바이트도 받지 못하거나 한 번의
  전송이 `timeout_s` 안에 끝나지 않으면 연결을 닫고 단절로 처리한다.
- `bye`, TCP 종료, TCP 오류, 프레임 길이 오류는 바로 단절이다.
- 단절이면 Core는 `RUNNING` 실행을 일시정지하고(`pause_cause = CONNECTION_LOST`) 다음 연결을 기다린다. 앱은 `LOST`가 되어 상태 갱신과 조작을 멈춘다.
- 단절 뒤 자동으로 재개하지 않는다. 사용자가 `resume`이나 `stop`을 보낸다.
