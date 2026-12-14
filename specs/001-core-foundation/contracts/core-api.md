# Contract: Core Python API

**Module root**: `core/motionlab_core/` (import 이름 `motionlab_core`) | 데이터 형식: [data-model.md](../data-model.md)

이 API는 Ubuntu에서 GUI 없이 쓰는 Core의 공개 인터페이스다. 3단계 시각화 인터페이스(`docs/architecture.md C11`)도 이 API 위에서 만든다.
여기에 없는 이름은 내부용이며 후속 기능이 직접 쓰지 않는다. 모든 오류는 `CoreError(code=...)`로 올린다.

## 장면과 시뮬레이션

```python
load_scene(path: str | Path) -> SceneDefinition          # YAML 장면 정의 읽기·검증 (INVALID_SCENE)

class Simulation:
    def __init__(self, scene: SceneDefinition, *, collision_policy: CollisionPolicyConfig | None = None) -> None
                                                         # 원본 모델 + 장면 합성, 초기 관절 상태, time=0, PAUSED.
                                                         # collision_policy가 None이면 configs/collision/default.yaml
    scene: Scene                                         # 현재 장면 (scene_id, model_id 포함)
    status: SimulationStatus
    timestep: float                                      # 원본 모델 값 [s]

    # 수명주기
    def step(self, n: int = 1) -> None                   # PAUSED에서만. n ≥ 1
    def run(self, realtime_factor: float | None = None) -> None   # 백그라운드 연속 실행. None이면 최대 속도
    def pause(self) -> None
    def reset(self) -> None                              # 장면 초기 상태로 (data-model 참고)
    def switch_scene(self, scene: SceneDefinition) -> None        # PAUSED에서만, 전환 후 reset
    def close(self) -> None                              # 실행 스레드 정지, 모델·데이터 참조 해제 → CLOSED. 여러 번 호출 가능,
                                                         # 컨텍스트 매니저 지원. 그 뒤 status 외 호출은 INVALID_STATE

    # 상태
    def time(self) -> float
    def joint_state(self) -> JointState
    def set_joint_state(self, state: JointState) -> None # PAUSED에서만. 시간 불변, 파생값 갱신
    def snapshot(self) -> SimulationSnapshot
    def restore(self, snap: SimulationSnapshot) -> None  # PAUSED에서만

    # 구동과 외력
    def set_actuator_targets(self, targets: ActuatorTargets) -> None
    def actuator_targets(self) -> ActuatorTargets        # 참조(목표) 값. 실제 값은 joint_state()
    def apply_external_force(self, force: ExternalForce) -> None
    def clear_external_forces(self) -> None

    # 물리 접촉 관찰
    def contacts(self) -> tuple[Contact, ...]            # 현재 물리 상태의 접촉과 접촉력
```

## 진단 계산

현재 시뮬레이션 상태를 바꾸지 않는다. `joint_positions`를 주지 않으면 현재 상태의 복사본으로 계산한다.

```python
class Kinematics:                                        # Simulation.kinematics 로 얻음
    def link_pose(self, body: str, joint_positions=None) -> Pose
    def tcp_pose(self, joint_positions=None) -> Pose     # attachment_site
    def jacobian(self, target: str = "tcp", joint_positions=None) -> Jacobian   # "tcp" 또는 body 이름

class Dynamics:                                          # Simulation.dynamics
    def terms(self, joint_positions=None, joint_velocities=None) -> DynamicsTerms
    def inverse(self, q, qd, qdd) -> InverseDynamicsResult
    def forward(self, q, qd, tau) -> ForwardDynamicsResult

class CollisionChecker:                                  # Simulation.collision (정책은 설정에서)
    def check_state(self, joint_positions) -> StateCheckResult
    def check_interval(self, start, end) -> IntervalCheckResult
    def distance(self, geom1: str, geom2: str, joint_positions=None) -> PairDistance
```

## 공통 수학 (`motionlab_core.transforms`)

```python
to_display_position(m) -> mm;  from_display_position(mm) -> m
to_display_angle(rad) -> deg;  from_display_angle(deg) -> rad
quat_normalize(q) -> q;  quat_multiply(a, b);  quat_conjugate(q)
quat_to_matrix(q) -> 3x3;  matrix_to_quat(R) -> q (w ≥ 0로 정규화)
rpy_to_quat(roll, pitch, yaw) -> q    # 고정축 X→Y→Z
quat_to_rpy(q) -> (roll, pitch, yaw)
pose_to_se3(Pose) -> 4x4;  se3_to_pose(T) -> Pose;  se3_inverse(T)
pose_error(a: Pose, b: Pose) -> (position_error_m, rotation_error_rad)   # 최소 상대 회전각, q와 -q는 같음
to_scipy_quat(q) / from_scipy_quat(q)   # (x,y,z,w) 변환은 이 두 함수에서만
```

## 실행과 기록

```python
# motionlab_core.config
load_run_config(path) -> RunConfig                       # INVALID_CONFIG. 상대 경로는 설정 파일 폴더 기준

# motionlab_core.recording
execute_run(config: RunConfig, *, on_step=None) -> RunResult
    # 실행 진입점. 실행 스레드 없이 step(1)을 steps번 반복하고 <output_dir>/<RunId>/에 기록한다.
    # on_step(k)는 k번째 step 직후 호출(시험용 주입 지점).
    # 설정·장면·충돌 정책 오류는 기록 폴더를 만들기 전에 올린다(INVALID_CONFIG·INVALID_SCENE).
    # 기록 폴더를 만들지 못하면 RECORD_WRITE_FAILED.
    # 그 밖의 예외는 기록한 뒤 status="failed" 결과를 돌려주고, KeyboardInterrupt는 기록한 뒤 다시 올린다.
    # 어느 경로든 Simulation.close()와 기록 파일 닫기를 끝낸 뒤 summary.csv를 마지막에 쓴다(spec SC-009).
RunResult(run_id: str, run_dir: Path, status: str, error_code: str | None)   # status ∈ completed · failed

class RunRecorder:                                       # 기록 폴더와 파일. execute_run이 쓴다
    def __init__(self, config: RunConfig) -> None        # <output_dir>/<RunId>/ 생성. 실패하면 RECORD_WRITE_FAILED
    def open(self) -> None                               # run.log, config.yaml 사본, (선택) timeseries.csv
    def log(self, message: str) -> None                  # run.log 한 줄
    def timeseries_row(self, step, sim_time, ref, q, qd) -> None   # timeseries가 켜져 있을 때만 쓴다
    def close(self) -> bool                              # 파일을 모두 닫고 모두 닫혔는지 돌려준다. 여러 번 호출 가능
    def write_summary(self, row) -> None                 # summary.csv 1행. close() 뒤에 쓴다
```

CLI: `PYTHONPATH=core python -m motionlab_core.run --config <run.yaml>` — 종료 코드 0(성공), 1(실행 실패), 2(설정 오류).
