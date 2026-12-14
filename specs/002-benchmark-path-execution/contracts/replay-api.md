# Contract: 경로 실행 Python API

**Module root**: `core/motionlab_core/` | 데이터 형식: [data-model.md](../data-model.md) | 1단계 API: `specs/001-core-foundation/contracts/core-api.md`

1단계 API는 바꾸지 않고 아래를 더한다. 3단계 시각화 인터페이스(`docs/architecture.md C11`)는 이 API와 1단계 API 위에서 만든다.
모든 오류는 1단계와 같이 `CoreError(code=...)`로 올린다.

## 경로와 시간표 (`motionlab_core.paths`)

```python
load_path(path: str | Path) -> JointPath              # YAML 경로 파일 읽기·형식 검증 (INVALID_PATH, INVALID_TIMING, DIMENSION_MISMATCH, NON_FINITE)
validate_path(path: JointPath, scene: Scene) -> None    # 관절 한계(OUT_OF_RANGE), 모델·장면 일치(MODEL_SCENE_MISMATCH)
build_timetable(path: JointPath, rule: TimetableRule | None) -> Timetable
                                                    # path.times가 있으면 그대로(source="path"), 없으면 rule 적용.
                                                    # 둘 다 없으면 INVALID_CONFIG (research R6)
reference_at(path: JointPath, timetable: Timetable, t: float) -> np.ndarray   # q_ref(t), t > duration이면 마지막 waypoint
```

`JointPath`는 data-model §JointPath의 코드 이름이다(`pathlib.Path`와 구분).

## 경로 실행 (`motionlab_core.replay`)

```python
class PathExecution:
    # Simulation.new_execution(...)으로만 만든다. 직접 생성하지 않는다.
    mode: ReplayMode
    status: ExecutionStatus
    def start(self) -> None                          # 백그라운드 연속 실행. READY에서만
    def advance(self, n: int = 1) -> ExecutionStatus # 동기로 tick n개 진행(시험·CLI용). READY·PAUSED에서만
    def pause(self) -> None
    def resume(self) -> None
    def stop(self) -> None                           # STOPPED(USER_STOP)
    def wait(self, timeout: float | None = None) -> ExecutionStatus   # 연속 실행이 끝나거나 멈출 때까지
    def progress(self) -> tuple[int, int]            # (진행한 tick, 전체 tick). PHYSICS 전체 tick은 duration+settle의 step 수
    def result(self) -> KinematicReplayResult | PhysicsExecutionResult
                                                     # COMPLETED·STOPPED에서만. 그 밖은 INVALID_STATE

class Simulation:                                    # 1단계 클래스에 추가
    def new_execution(self, path: JointPath, mode: ReplayMode, *,
                      timetable_rule: TimetableRule | None = None,
                      physics: PhysicsSettings | None = None,
                      on_tick: Callable[[int], None] | None = None) -> PathExecution
        # PAUSED이고 진행 중(READY·RUNNING·PAUSED) 실행이 없을 때만. 아니면 INVALID_STATE (spec FR-025)
        # 경로 검증과 시간표 생성은 여기서 한다(실행 전에 오류).
        # PHYSICS는 첫 waypoint 판정이 VALID가 아니면 INVALID_START_STATE.
        # physics를 생략하면 tolerances.yaml의 승인된 마무리 구간·최종 도달 허용차와 기본 기록 간격을 쓴다.
        # on_tick(k)는 k번째 tick 직후 호출(시험용 주입 지점, 1단계 execute_run의 on_step과 같은 용도)
    def active_execution(self) -> PathExecution | None
    # reset()은 진행 중 실행을 STOPPED(RESET)로 끝낸 뒤 1단계 reset을 한다.
    # close()는 진행 중 실행을 STOPPED(CLOSED)로 끝내고 스레드를 정리한 뒤 닫는다.

@dataclass(frozen=True)
class PhysicsSettings:
    settle_s: float                                  # research R13 (확정 2.0)
    final_reach_tolerance_rad: float                 # research R13 (확정 0.03)
    record_every_steps: int = 10
```

- 실행 시작(첫 tick 전): 첫 waypoint를 속도 0으로 `set_joint_state`, 액추에이터 목표도 첫 waypoint(spec FR-021).
- `KINEMATIC` tick: 다음 표본의 관절 상태 적용 → TCP·단일 상태 판정 기록. 시뮬레이션 시간 불변(research R8).
- `PHYSICS` tick: `ref((k)·timestep)`를 목표로 설정 → `step(1)` → 실제 상태·접촉 확인. 금지 접촉이면 `STOPPED(FORBIDDEN_CONTACT)`,
  비유한 상태 또는 MuJoCo 수치 경고가 있으면 `STOPPED(NUMERICAL_ERROR)`(research R7, R9). 수치 오류가 난 step의 표본은 남기지 않고
  마지막 유한 표본(없으면 시작 자세)을 최종 오차 계산에 쓴다.
- 실행이 진행 중인 동안 `Simulation`의 상태 변경 API(`set_joint_state`, `restore`, `switch_scene`, `step`, `run`)는 `INVALID_STATE`다.
  조회와 진단 계산은 허용한다.

## 실행과 기록 (`motionlab_core.replay_run`)

```python
load_replay_config(path) -> ReplayConfig            # INVALID_CONFIG. 형식: replay-config-and-records.md
execute_replay(config: ReplayConfig, *, on_tick=None) -> ReplayRunResult
    # 1단계 execute_run과 같은 순서: 설정·장면·경로 오류는 기록 폴더 전에 올린다. 기록 폴더 생성 실패는 RECORD_WRITE_FAILED.
    # 실행 중 예외는 기록 뒤 status="failed", KeyboardInterrupt는 기록 뒤 다시 올린다. summary.csv는 마지막에 쓴다.
ReplayRunResult(run_id, run_dir, status, error_code, verdict, acceptance)
```

CLI: `PYTHONPATH=core python -m motionlab_core.replay_run --config <replay.yaml>` — 종료 코드 0(실행 완료, 판정과 무관), 1(실행 실패·중단),
2(설정·장면·경로 오류). 판정(유효·합격)은 종료 코드가 아니라 기록으로 본다.
