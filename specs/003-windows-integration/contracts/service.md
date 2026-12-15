# Contract: Core 서비스와 Core API 추가

1·2단계 API(`specs/001-core-foundation/contracts/core-api.md`, `specs/002-benchmark-path-execution/contracts/replay-api.md`)는 바꾸지 않고 아래를 더한다.

## Core API 추가

```python
class Simulation:
    def new_execution(..., realtime_factor: float | None = None) -> PathExecution
        # None(기본): 최대 속도, 지금과 같음. 유한한 양수: 실제 시간 대비 배속. 그 밖은 INVALID_INPUT.
        # 판정·기록 상태는 값과 무관하게 같다(research R6).

class PathExecution:
    def observation(self) -> ExecutionObservation | None   # 마지막으로 끝난 tick의 값 묶음. data-model 참고
```

```python
# motionlab_core.replay_run — CLI와 서비스가 함께 쓰는 기록 절차(research R11)
class ReplayRecording:
    @classmethod
    def begin(cls, config: ReplayConfig, sim: Simulation, execution: PathExecution, *,
              path_bytes: bytes, policy_bytes: bytes, meter: ResourceMeter | None = None) -> ReplayRecording   # RECORD_WRITE_FAILED
        # path_bytes, policy_bytes는 실행에 실제로 쓴 파일 내용(사본과 SHA-256에 쓴다)
    def finish(self, *, resources_released: bool) -> ReplayRunResult                                     # summary.csv를 마지막에 씀
```

`execute_replay`의 동작, 기록 파일, 종료 코드는 그대로다.

## 서비스 설정 (`configs/service/default.yaml`)

알 수 없는 키, 중복 키, 타입 불일치, 범위 위반은 시작 전에 `INVALID_CONFIG`(종료 코드 2)다. 상대 경로는 설정 파일 기준이다.

| 키 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `port` | 정수 1024–65535 | 예 | `127.0.0.1`에서 기다릴 포트. 주소는 설정으로 바꿀 수 없다 |
| `initial_scene` | 문자열 | 예 | 시작할 장면의 `key` |
| `scene_dirs`, `path_dirs` | 경로 목록 | 예 | 준비된 장면·경로 폴더 |
| `benchmark` | `{cases, revalidation, paths}` | 아니오 | Benchmark 자산. 없으면 Benchmark 없이 동작한다(`docs/requirements.md FR-001`) |
| `collision_policy`, `tolerances`, `output_dir` | 경로 | 예 | 2단계 실행 설정과 같은 뜻 |
| `timetable` | 표 | 예 | 2단계와 같은 형식. 경로에 시간이 없을 때 쓴다 |
| `heartbeat_s`, `timeout_s`, `publish_hz` | 실수 > 0 | 예 | research R10 승인 값. `timeout_s ≥ 2 · heartbeat_s` |

목록의 항목 하나가 잘못돼도 서비스는 시작하고 그 항목을 `error`로 보인다. `initial_scene`을 읽지 못하면 시작하지 않는다.

## CLI

```bash
PYTHONPATH=core python -m motionlab_core.service --config configs/service/default.yaml
```

- 시작하면 기본 모델을 만들고 장면 합성을 한 번 해 둔 뒤 `listening on 127.0.0.1:<port>`를 출력한다.
- `Ctrl+C`(SIGINT)와 SIGTERM에서 정상 종료한다. 앱에 `bye(CORE_SHUTDOWN)`을 보내고, 진행 중 실행을 `STOPPED(CLOSED)`로 끝내 기록하고, 소켓·스레드·
  시뮬레이션을 정리한다. 앱이 연결을 끊어도 종료하지 않는다(spec FR-007).
- 종료 코드: 0 정상 종료, 1 실행 중 오류, 2 설정·포트 사용 중·초기 장면 오류.

## 실행 기록

기록 폴더는 2단계와 같다. 서비스 실행은 다음이 다르다.

| 파일 | 내용 |
| --- | --- |
| `config.yaml` | 서비스가 만든 2단계 형식의 실행 설정. 경로는 절대 경로다. 이 파일로 `python -m motionlab_core.replay_run`을 실행하면 같은 판정과 기록 상태가 나온다(spec FR-024, 비교 대상은 research R6) |
| `events.csv` | 서비스 실행만. `at_utc`, `event`, `reason`, `tick`, `sim_time_s`, `path_time_s` |
| `summary.csv` | 열은 2단계와 같다. `resources_released`는 기록 파일이 닫히고 실행 스레드가 끝났는지를 뜻한다 |

`event` 값: `START`, `PAUSE`(`USER` · `CONNECTION_LOST`), `RESUME`, `DISCONNECTED`(`APP_CLOSED` · `TCP_CLOSED` · `TIMEOUT` · `REPLACED` · `PROTOCOL_ERROR` · `INTERNAL_ERROR`), `RECONNECTED`, `END`(실행 상태와 중단 사유, `reason`에 실제
배율 `realtime_ratio=<값>` 포함).
