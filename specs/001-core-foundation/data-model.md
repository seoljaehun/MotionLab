# Data Model: Core 기반 및 검증 (core-foundation)

**Date**: 2026-12-13 | **Spec**: [spec.md](spec.md) | **Research**: [research.md](research.md)

이 문서는 `docs/architecture.md §위험과 미결정`의 **상태·장면 데이터 형식** 계약의 문서 정본이다. 코드 정본은
`core/motionlab_core/contracts.py` 한 곳이며, 후속 기능은 두 곳을 참조한다. 단위·프레임·자세 표현은
`docs/architecture.md §구성요소 간 약속`을 따르고 여기서는 다시 정의하지 않는다.

공통 규칙:

- 모든 실수 배열은 `float64`이고 읽기 전용으로 반환한다. 내부 단위는 SI다.
- 관절 순서는 원본 J1→J6(`shoulder_pan`, `shoulder_lift`, `elbow`, `wrist_1`, `wrist_2`, `wrist_3`)이며 길이 6이다.
- Quaternion은 `(w, x, y, z)` 단위 Quaternion이다. 노름이 `1 ± 1e-9`를 벗어나면 입력 오류다.
- 모든 데이터는 불변(frozen dataclass)이다. 바꾸려면 새 값을 만든다.

## 식별자

| 이름 | 형식 | 규칙 |
| --- | --- | --- |
| `ModelId` | `menagerie/universal_robots_ur5e@<커밋 40자>+sha256:<12자>` | 커밋은 로봇 모델 정본 상수, 해시는 `ur5e.xml` 내용. 원본이 바뀌면 ID가 바뀐다 |
| `SceneId` | `<scene name>@sha256:<12자>` | 정규화한 장면 정의(모델 ID 포함)의 해시. 같은 정의 → 같은 ID (spec FR-004) |
| `RunId` | `<YYYYMMDDTHHMMSSZ>-<6자 hex>` | 실행 기록 폴더 이름 |

## 장면

### SceneDefinition

| 필드 | 타입 | 필수 | 검증 |
| --- | --- | --- | --- |
| `name` | str | 예 | `[a-z0-9_-]{1,64}` |
| `base_proxy` | str | 예 | 값은 `pose_base_proxy`만 허용. 키가 없거나 중복이면 `INVALID_SCENE` |
| `obstacles` | list[Obstacle] | 아니오(기본 빈 목록) | 이름 유일. 종류가 `base_proxy`이거나 이름이 `pose_base_proxy`면 `INVALID_SCENE`(베이스 원통 개수 위반) |
| `initial_joint_positions` | 6 실수 | 아니오 | 유한값, 관절 한계 안. 없으면 Home |

### Obstacle

| 필드 | 타입 | 검증 |
| --- | --- | --- |
| `name` | str | `[a-z0-9_-]{1,64}`, 장면 안에서 유일 |
| `shape` | enum `box` · `cylinder` · `sphere` | 그 밖의 값은 `INVALID_SCENE` |
| `position` | 3 실수 [m], World | 유한값 |
| `orientation` | Quaternion `(w, x, y, z)` | 단위 Quaternion |
| `size` | box `[hx, hy, hz]`, cylinder `[radius, half_length]`, sphere `[radius]` [m] | 개수 일치, 모두 `> 0`, 유한값 |

베이스 원통의 형상 값은 장면 파일에 쓰지 않는다. `docs/architecture.md §구성요소 간 약속` 베이스 충돌 형상을 코드 상수 한 곳에 둔다.

### Scene (불러온 장면)

`scene_id`, `model_id`, `definition`, `initial_joint_positions`(지정 값 또는 Home), 충돌 형상 목록(이름, 소속 body, 범주)을 가진다.
충돌 형상의 범주는 `robot_link`, `base_proxy`, `floor`, `obstacle`이다.

## 관절 상태와 입력

### JointState

| 필드 | 타입 | 비고 |
| --- | --- | --- |
| `model_id`, `scene_id` | 식별자 | 다른 장면에 적용하면 `MODEL_SCENE_MISMATCH` |
| `positions` | 6 실수 [rad] | 필수 |
| `velocities` | 6 실수 [rad/s] | 조회 시 채움, 적용 시 선택(없으면 0) |
| `accelerations` | 6 실수 [rad/s²] | 조회 전용. MuJoCo `qacc` 그대로다. `step` 뒤에는 그 step을 적분하는 데 쓴 가속도, 곧 step 직전 상태에서 계산한 값이다(위치·속도보다 한 step 늦음). reset·관절 상태 적용·snapshot 복원 직후에는 현재 상태의 값이다 |
| `sim_time` | 실수 [s] | 조회 전용 |

### ActuatorTargets

`positions`: 6 실수 [rad]. 각 값은 원본 MJCF의 `ctrlrange` 안이어야 하며, 벗어나면 잘라내지 않고 `OUT_OF_RANGE`다(spec FR-016).

### ExternalForce

| 필드 | 타입 | 비고 |
| --- | --- | --- |
| `body` | str | 로봇 링크 body 이름. 없는 이름이면 `INVALID_INPUT` |
| `wrench` | 6 실수 `[Fx, Fy, Fz, Tx, Ty, Tz]` [N, N·m] | World 프레임, body COM에 작용 |

## 계산 결과

각 결과 필드의 프레임과 단위는 아래 표와 §관절 상태와 입력, §검증 결과의 표가 문서 정본이다. 코드에서는 `contracts.py`의 `FIELD_FRAMES_UNITS` 등록표 한 곳에
`(타입 이름, 필드 이름) → (프레임, 단위)`로 둔다(spec FR-017). 프레임이 없는 값은 `joint`(관절 공간) 또는 `none`으로 적는다.

| 이름 | 필드 | 프레임·단위 |
| --- | --- | --- |
| `Pose` | `position`(3), `quaternion`(4, `w,x,y,z`), `frame`(`"world"`) | m, 단위 Quaternion |
| `Jacobian` | `matrix`(6×6), `target`(site·body 이름) | 위 3행 선속도[m/rad], 아래 3행 각속도[1], World 기준, 기준점은 대상 원점 |
| `DynamicsTerms` | `mass_matrix`(6×6), `bias_force`(6), `gravity_force`(6) | kg·m², N·m |
| `InverseDynamicsResult` | `joint_forces`(6) | N·m. 입력은 위치·속도·가속도 |
| `ForwardDynamicsResult` | `joint_accelerations`(6) | rad/s². 입력은 위치·속도·관절 힘 |
| `Contact` | `geom1`, `geom2`, `category`, `position`(3), `normal`(3), `force_world`(3), `distance` | World, N, m. 물리 시뮬레이션의 접촉(기하 판정과 별개, spec FR-022). `normal`은 geom1 → geom2 방향 단위 벡터, `force_world`는 geom1이 geom2에 가하는 힘(geom1이 받는 힘은 `−force_world`), 법선 성분 `force_world · normal > 0`은 두 형상을 밀어내는 힘, `distance < 0`은 침투. geom1·geom2 순서는 MuJoCo 접촉 순서를 따른다 |

## 시뮬레이션 상태

### SimulationStatus

`PAUSED` | `RUNNING` | `CLOSED`. 불러온 직후와 reset 직후는 `PAUSED`다. `close()`(컨텍스트 종료 포함) 뒤에는
`CLOSED`이고 다시 열 수 없다. 이때 실행 스레드는 끝나 있고 MuJoCo 모델·데이터 참조는 해제되어 있다(spec SC-009).

| 동작 | `PAUSED`에서 | `RUNNING`에서 | `CLOSED`에서 |
| --- | --- | --- | --- |
| `step(n)` | 허용 | `INVALID_STATE` | `INVALID_STATE` |
| `run()` | `RUNNING`으로 | `INVALID_STATE` | `INVALID_STATE` |
| `pause()` | 아무 변화 없음 | `PAUSED`로 | `INVALID_STATE` |
| `reset()`, 관절 상태 적용, snapshot 복원, 장면 전환 | 허용 | `INVALID_STATE` | `INVALID_STATE` |
| 조회, 구동 입력·외력 설정, 진단 계산 | 허용 | 허용 | `INVALID_STATE` |
| `close()` | `CLOSED`로 | 스레드 정지 후 `CLOSED`로 | 아무 변화 없음 |
| `status` | 허용 | 허용 | 허용 |

### SimulationSnapshot

`model_id`, `scene_id`, `sim_time`, `physics_state`(MuJoCo 전체 적분 상태 벡터, 구동 입력과 외력 포함). 다른 장면에서 복원하면 `MODEL_SCENE_MISMATCH`.

reset 결과: `qpos` = 장면 초기 관절 상태, `qvel` = 0, 구동 입력 = 장면 초기 관절 상태, 외력 = 0, `sim_time` = 0, 파생값 갱신.

## 검증 결과 (충돌·유효 판정)

판정 정책은 [contracts/collision-policy.md](contracts/collision-policy.md)를 따른다.

### Verdict

`VALID` | `INVALID` | `INCOMPLETE`.

### PairDistance

`geom1`, `geom2`, `category`(`self` · `base` · `floor` · `obstacle`), `distance`[m](`distance_report_max`에서 잘림), `points`(두 최근접점, World). 거리가 `distance_report_max`에서 잘린 쌍은 MuJoCo가 최근접점을 계산하지 않으므로 `points`가 0으로 채워지며 의미가 없다.

### StateCheckResult

| 필드 | 내용 |
| --- | --- |
| `verdict` | Verdict |
| `joint_positions` | 검사한 6 관절각 |
| `violations` | 거리 ≤ margin인 PairDistance 목록(무효일 때) |
| `min_distance` | 판정 대상 쌍 중 최소 PairDistance |
| `policy` | 적용한 정책 값(margin, 허용 접촉 규칙 버전) |
| `incomplete_reason` | `NON_FINITE_DISTANCE`(미완료일 때). 단일 상태 판정의 미완료 원인은 이것뿐이다 |

### IntervalCheckResult

| 필드 | 내용 |
| --- | --- |
| `verdict` | Verdict |
| `start`, `end` | 구간 양 끝 관절각 |
| `policy` | `interpolation="joint_linear"`, `max_joint_step`, `max_samples`, margin |
| `sample_count`, `checked_count` | 계획한 표본 수, 실제 검사한 표본 수 |
| `first_invalid` | 처음 무효인 표본의 index·보간 비율 `s ∈ [0, 1]`·StateCheckResult |
| `incomplete_reason` | `SAMPLE_LIMIT_EXCEEDED` · `NON_FINITE_DISTANCE` 두 가지뿐이다([collision-policy](contracts/collision-policy.md) §관절 구간 판정) |

## 오류

`CoreError`(예외)는 `code`와 사람이 읽을 메시지, 문제 필드 경로를 가진다. 검사 미완료는 예외가 아니라 결과(`INCOMPLETE`)다.

| code | 뜻 |
| --- | --- |
| `DIMENSION_MISMATCH` | 배열 길이·모양 불일치 |
| `NON_FINITE` | NaN·무한대 |
| `OUT_OF_RANGE` | 관절 한계·구동 입력 범위 위반 |
| `MODEL_SCENE_MISMATCH` | 다른 모델·장면의 상태·snapshot |
| `INVALID_SCENE` | 장면 정의 위반. 장면 정의 안의 형식 오류(단위가 아닌 Quaternion, 크기, 이름, 초기 관절 상태 포함)는 모두 이 code다 |
| `INVALID_CONFIG` | 설정 값·키 위반 |
| `INVALID_INPUT` | 장면 정의 밖의 그 밖의 API 입력 위반(없는 body·site 이름, API에 직접 넘긴 단위가 아닌 Quaternion 등) |
| `INVALID_STATE` | 현재 수명주기 상태에서 허용되지 않는 동작 |
| `RECORD_WRITE_FAILED` | 실행 기록을 쓰지 못함 |

## 실행 기록

[contracts/run-config-and-records.md](contracts/run-config-and-records.md)에 필드를 정의한다. 요약 기록(`summary.csv`, 1행)은 항상,
시계열(`timeseries.csv`)은 설정으로 켠 경우에만 쓴다.
