# progress — 001-core-foundation

## 2026-12-13 20:34 · Claude Code · 실행 A (specify → clarify) 멈춤
- 상태: spec·품질 체크리스트 작성, clarify 질문 3개 반영. 미커밋. git 기능 브랜치 없음(`main`, `.specify/extensions.yml` 없음 → 브랜치 hook 미실행). 활성 기능은 `.specify/feature.json`.
- 결정: 착수 문서 `kickoff/core-foundation.md`를 입력으로 사용. 착수 조건(헌법 확정)은 `325d802`로 충족. clarify 후보 중 구간 보간 방식·외력 프레임·reset 세부 범위는 kickoff가 설계 시점으로 지정해 plan으로 넘김.
- 대기: 맡겨진 미결정 결과(허용 접촉 범위, margin 규칙, 성능 기준 없음)를 docflow Update로 `docs/architecture.md §위험과 미결정`·`docs/requirements.md §미결정`에 반영할지 사용자 결정.
- 다음: 실행 B(plan → checklist → tasks → analyze). plan에서 허용차·margin 기본값·구간 표본 정책·데이터 계약 정의 위치를 정함.

## 2026-12-13 20:41 · Claude Code · 실행 B plan (Phase 0) 질문 직전
- 상태: 브랜치 `001-core-foundation`, 마지막 커밋 `1e46296`. 미커밋: `plan.md`(템플릿 상태), `research.md` 작성 완료.
- 결정: 베이스 원통–shoulder_link가 Home에서 9.6 cm 겹쳐 물리 접촉 제외 추가(research R4). 판정 규칙 "거리 ≤ margin이면 무효"(R5).
- 대기: margin 기본값, 구간 `max_joint_step`, 허용차 제안표(research R14) 승인.
- 다음: 답을 research R14와 설정 값에 반영한 뒤 data-model·contracts·quickstart·plan 작성.

## 2026-12-13 20:43 · Claude Code · 실행 B plan (Phase 0) 답 직후
- 결정: margin 기본값 `0.002 m`, `max_joint_step` `0.005 rad`, research R14 허용차 제안표 승인(사용자 답). R14를 확정으로 갱신.
- 다음: data-model·contracts·quickstart·plan 작성 후 checklist → tasks → analyze.

## 2026-12-13 20:49 · Claude Code · 실행 B 멈춤 (analyze 뒤)
- 상태: plan·research·data-model·contracts 4개·quickstart·checklists/contracts-validation.md(31항목, 검토자 미표시)·tasks.md(61 task) 작성. 브랜치 `001-core-foundation`, 마지막 커밋 `1e46296`, 위 파일 모두 미커밋.
- 대기: analyze C1(CRITICAL) — T044 접촉력 평형·T041 액추에이터 응답의 합격 조건과 허용차가 research R14에 없음. 사용자 승인으로 R14에 추가 필요.
- 대기: analyze H1(HIGH) — T036의 Home 최소 거리 기대값 `0.003899 m`가 Core와 같은 계산(mj_geomDistance)에서 나옴. 독립 기준값으로 바꾸거나 수치 기대를 빼야 함.
- 대기: checklists/contracts-validation.md 미검토(0/31) — implement 관문에서 걸림. 맡겨진 미결정의 docflow 반영 여부(이전 항목) 그대로.
- 다음: 위 지적 처리(tasks·research 수정, 필요 시 tasks부터 재실행) 후 실행 C.

## 2026-12-13 20:53 · Claude Code · 실행 B analyze 지적 처리 (답 직후)
- 결정: C1 — 액추에이터 응답 "shoulder_pan +0.2 rad, 1.0 s 뒤 오차 < 처음 오차의 50%", 접촉력 "Σ Jᵀf와 제약력 절대 1e-6 N·m 일치, 법선력 > 0"(정지 평형 조건 삭제)을 R14에 추가(사용자 승인). H1 — Home 수치 기대 삭제, VALID와 최소 쌍만 확인(사용자 선택). M1–M3·L1·L2는 문구 수정.
- 다음: 수정 반영 후 analyze 재실행.

## 2026-12-13 20:53 · Claude Code · 실행 B analyze 재실행 멈춤
- 상태: C1·H1·M1·M2·M3·L1·L2 반영. 재실행 결과 CRITICAL 0, HIGH 0, 남은 것은 L3(FR-017 확인 task 없음, 선택)뿐. 실행 B 산출물 미커밋.
- 대기: checklists/contracts-validation.md 검토(0/31 표시) — implement 관문. 맡겨진 미결정의 docflow 반영은 구현·시험 뒤.
- 다음: 커밋 승인 후 실행 C(첫 대상 Phase 1–3, MVP).

## 2026-12-13 20:56 · Claude Code · 실행 B analyze L3 보완
- 결정: FR-017은 `contracts.py`의 `FIELD_FRAMES_UNITS` 등록표(T008)와 완전성·일치 시험 T062로 확인. ID 재번호를 피하려고 T062를 Phase 9에 추가. analyze 지적은 모두 처리(남은 지적 0).
- 다음: 실행 B 산출물 커밋 승인 후 실행 C.

## 2026-12-14 14:16 · Claude Code · 실행 C 전 contracts-validation 체크리스트 검토
- 상태: checklists/contracts-validation.md 31/31 통과. 26개는 기존 문서로 충족, 5개는 문서 보완 후 체크. 미커밋.
- 결정: CHK003 — 미완료 원인을 단일 상태 `NON_FINITE_DISTANCE`, 구간 `SAMPLE_LIMIT_EXCEEDED`·`NON_FINITE_DISTANCE`로 한정(data-model). CHK008 — 접촉 normal은 geom1→geom2, `force_world`는 geom1이 geom2에 가하는 힘, 법선 성분 > 0이 밀어냄(MuJoCo 바닥 위 구 사례로 확인, data-model·research R9·T044). CHK019 — 구성요소 ID에 `docs/architecture.md` 경로 표기(plan·research R11·core-api). CHK020 — SC-004의 허용 접촉 사례를 self·base·floor 범주로 한정, Home에서 인접 링크·베이스 원통–shoulder·베이스 원통–바닥이 겹침/맞닿음을 확인해 T036에 반영. CHK022 — SC-009 대상 자원(실행 스레드, 기록 파일 핸들, 시뮬레이션 데이터)을 명시하고 T058·`resources_released` 정의에 반영.
- 대기: `close()` 이후 호출 동작, 중단 시 CLI 종료 코드는 미정(체크리스트 범위 밖, 필요 시 결정). spec.md가 plan·tasks보다 나중에 수정됐지만 SC 문구 보완뿐이라 재실행 불필요로 판단.
- 다음: 변경 커밋 승인 후 실행 C(Phase 1–3).

## 2026-12-14 14:33 · Claude Code · 실행 C Phase 1 (T001–T005) 멈춤
- 상태: T001–T005 완료, 미커밋(마지막 커밋 `da1f11d`). `pytest --collect-only` exit 5(시험 0개, 정상), YAML 값·타입 확인.
- 결정: `tolerances.yaml` 키는 항목별 묶음 + 단위 접미사(`fk.position_m`, `jacobian.fd_step_rad` 등). 숫자는 PyYAML이 float로 읽도록 `1.0e-9` 형식. `determinism: exact`는 문자열이라 T013의 "양수 값" 검사에서 예외 처리 필요. `.gitignore`에 `*.pyc` 추가. `tests/fixtures/`는 빈 폴더라 T015 전까지 git에 안 잡힘.
- 다음: Phase 2(T006–T015). T013·T014는 위 키 구조를 따름.

## 2026-12-14 14:42 · Claude Code · 실행 C T006–T008 멈춤
- 상태: `errors.py`·`yaml_io.py`·`contracts.py` 작성, T006–T008 체크. 미커밋(마지막 커밋 `caf4277`). 수동 확인 스크립트로 중복 키·알 수 없는 키·타입 불일치·배열 읽기 전용·모양 오류·등록표 필드 존재 확인. `pytest` 시험 0개(정상).
- 결정: `yaml_io`의 오류 code는 호출자가 넘김(장면 `INVALID_SCENE`, 설정 `INVALID_CONFIG`). `expect_type`은 `bool`을 숫자로 받지 않고 `int`를 `float`로 받음. 계약 타입의 배열 모양 오류는 `DIMENSION_MISMATCH`, 변환 불가·잘못된 enum·ID 형식은 `INVALID_INPUT` — 장면 로더는 이보다 먼저 검사해 `INVALID_SCENE`으로 올려야 함.
- 결정: data-model에 이름만 있는 값을 타입으로 추가 — `StateCheckPolicy`·`IntervalCheckPolicy`(policy 필드), `FirstInvalid`, `GeomCategory`·`PairCategory`·`IncompleteReason`, `JOINT_NAMES`, `COLLISION_POLICY_VERSION`, `OBSTACLE_SIZE_LENGTH`. `Contact.category`는 data-model에 값 목록이 없어 `str`로 둠. 배열 필드 타입의 `==`는 배열 내용 비교, 해시 없음.
- 결정: `FIELD_FRAMES_UNITS` 단위 표기 — 행마다 다른 단위는 `"N (0:3), N·m (3:6)"`, `"m/rad (rows 0:3), 1 (rows 3:6)"`, 무차원은 `"1"`. T062가 이 표기를 data-model과 대조.
- 다음: T009(yaml_io 시험)부터 Phase 2 계속.

## 2026-12-14 14:50 · Claude Code · 실행 C T009–T012 멈춤
- 상태: `validation.py`·`transforms.py`와 시험 3개(`test_yaml_io`·`test_validation`·`test_transforms`) 작성, T009–T012 체크. `pytest tests/unit` 182 passed. 미커밋(마지막 커밋 `701440e`).
- 결정: 관절 한계는 경계 포함(`lo ≤ q ≤ hi`, MJCF range 의미). 검사 순서는 차원 → 유한값 → 한계. 검증 함수는 `code` 인자로 모든 위반을 `INVALID_SCENE` 하나로 바꿀 수 있음(장면 로더용). 한계 값은 인자로 받음 — MJCF에서 읽는 것은 모델 로딩 task 몫.
- 결정: `quat_to_rpy`는 짐벌 잠금(pitch = ±π/2)에서 `roll = 0`, pitch는 `atan2(−R20, hypot(R00, R10))`(`asin`은 ±π/2 근처에서 2e-8 오차로 1e-12 시험 실패). `matrix_to_quat`·SE(3)는 직교성·행렬식 허용차 1e-9(Quaternion 노름 허용차와 같은 수준)로 회전 행렬이 아니면 `INVALID_INPUT`.
- 결정: 시험 허용차는 `tolerances.yaml`의 `roundtrip.abs`를 시험 모듈에서 직접 읽음. T014 conftest 작성 시 fixture로 옮길 수 있음.
- 다음: T013(config 로딩), T014(conftest), T015(자산 무결성).

## 2026-12-14 14:54 · Claude Code · 실행 C T013–T015 멈춤 (Phase 2 끝)
- 상태: Phase 2 체크포인트 `pytest tests/unit tests/integration/test_asset_integrity.py` 210 passed. 세션 teardown 실패는 임시 probe 시험(해시 결과 변조, 원본 미변경)으로 확인 후 probe 삭제. 미커밋(마지막 커밋 `4a8b22f`).
- 결정: 충돌 정책 `margin_m`은 0 허용(collision-policy §경계), `distance_report_max_m > margin_m` 강제(잘린 거리가 margin 이하면 판정과 보고가 어긋남). 허용차는 `determinism`만 문자열 `exact` 고정, `actuator_response.joint`는 `JOINT_NAMES` 중 하나, `max_error_ratio` < 1, `step_rad` ≠ 0(부호 허용).
- 결정: tasks에 없는 `tests/unit/test_config.py` 추가(T013 검증). 해시 도구는 `tests/_asset_integrity.py`로 분리해 conftest·통합 시험이 공유. 자산 폴더가 없으면 autouse fixture는 비교를 건너뛰고 통합 시험이 실패시킴(`third_party/`는 git 밖). manifest에 커밋·파일 수 포함.
- 결정: `default_scene_path` fixture만 둠 — `load_scene`이 생기면 장면 객체 fixture 추가. `test_transforms`의 허용차는 `load_tolerances().roundtrip_abs`로 바꿈.
- 다음: Phase 3(US1, MVP) 시작 전 커밋.

## 2026-12-14 15:03 · Claude Code · 실행 C T016–T018 멈춤 (US1 시험 먼저)
- 상태: US1 시험 3개 작성, T016–T018 체크. 구현 전이라 3개 모두 수집 단계 ImportError(예상된 실패). 기존 210 passed. 미커밋(마지막 커밋 `5762501`).
- 결정: 시험이 정한 내부 API — `model.py`: `ORIGINAL_SCENE_XML`·`ORIGINAL_ROBOT_XML`, `compute_model_id()`, `load_robot_model()` → `joint_names`(MJCF `<이름>_joint`)·`joint_ranges`·`actuator_names`(=`JOINT_NAMES`)·`actuator_joint_names`·`ctrl_ranges`·`home_qpos`·`home_ctrl`·`tcp_site`·`timestep`·`model_id`(배열 읽기 전용). `scene.py`: `compose_scene(SceneDefinition)` → `.model`(MjModel)·`.scene`(`initial_joint_positions` 포함). `motionlab_core`에서 `CoreError`·`Simulation`·`SimulationStatus`·`load_scene` export.
- 결정: 시간은 `N × timestep` 곱이 아니라 timestep 누적값과 정확히 비교(MuJoCo `time += timestep`; 1234 step에서 곱셈값과 다름 확인). reset의 구동 입력·외력 초기화는 공개 API가 US5(T045·T047)에서 생기므로 그 전까지 `Simulation._data`로 확인(T021은 `_data` 이름 유지). reset 직후 physics_state가 새 Simulation과 정확히 같아야 함(warmstart 포함 → reset에 `mj_resetData` 사용 필요). `step(n≤0)`은 `INVALID_INPUT`, RUNNING 중 `run()`도 `INVALID_STATE`.
- 결정: T022 `load_scene` export와 시험 fixture가 `load_scene`·`SceneId`를 필요로 하므로 T020에서 최소 `load_scene`(최상위 키·기본 타입)과 정규화 `SceneId`를 먼저 구현하고, 장애물 schema 전체 검증은 T029에서 보강.
- 다음: T019(model.py)부터 구현. 합성 시제(add_geom은 base의 childclass `ur5e`를 물려받아 contype=conaffinity=1, add_exclude 후 Home 접촉 0개)는 scratch로 확인함.

## 2026-12-14 15:09 · Claude Code · 실행 C T019–T022 멈춤 (Phase 3 끝)
- 상태: `model.py`·`scene.py`·`simulation.py`·`__init__.py` 작성, T019–T022 체크. 전체 `pytest` 256 passed(US1 46 추가), lifecycle 5회 반복 통과, quickstart §5 첫 줄 `default@sha256:39cde05b94d9 0.0`, 종료 후 남은 스레드 없음. 미커밋(마지막 커밋 `71b9202`).
- 결정: T016 시험의 경로 버그 수정 — `menagerie_dir` fixture는 `third_party/menagerie`라 `universal_robots_ur5e/`를 붙임. 베이스 원통 geom은 `contype`·`conaffinity` = 1을 명시(childclass 상속에 기대지 않음).
- 결정: `load_scene`·`compose_scene`은 장애물이 있으면 `INVALID_SCENE`("not supported yet")로 거절 — T029(schema)·T030(합성)에서 교체. `SceneId` 정규화는 장애물 포함 형식까지 이미 구현. `Scene`의 충돌 형상 목록(범주)은 T030.
- 결정: `pause()`는 lock 밖에서 스레드 join(스레드가 step마다 lock을 잡음). `realtime_factor`는 유한한 양수만(`INVALID_INPUT`), 벽시계 대비 `Event.wait`로 맞춤. `restore`는 길이 불일치 `DIMENSION_MISMATCH`, 비유한값 `NON_FINITE`, `mj_setState` 뒤 `mj_forward`(재현 시험 통과로 warmstart 영향 없음 확인).
- 대기: `close()` 뒤 호출 동작은 여전히 미정 — 현재 `close()`는 실행 스레드만 멈추고(여러 번 호출 가능) 이후 호출을 막지 않음. SC-009 자원 해제 확인(T058) 때 정할 것을 추천.
- 다음: Phase 3 체크포인트 충족. 커밋 후 Phase 4(US2, T023~).

## 2026-12-14 15:21 · Claude Code · 실행 C T023–T025 멈춤 (Phase 4 끝)
- 상태: 기준 FK·기구학 시험·`Kinematics` 작성, T023–T025 체크. 구현 전 99 failed(예상) → 구현 후 99 passed, 전체 `pytest` 355 passed. 실측 최대 오차 FK 2.5e-16 m·8.9e-16 rad, Jacobian 대 차분 2.1e-10(허용차 1e-9·1e-6). 미커밋(마지막 커밋 `01650b5`).
- 결정: 기준 FK는 `<default>` class 상속(joint `class` → 조상 body `childclass` → 부모 default, MuJoCo 기본 axis `0 0 1`)을 직접 해석하고, hinge가 body 원점이 아니면 거절. 회전 비교는 대각합·반대칭 성분 atan2(작은 각에서 arccos 정밀도 손실 회피), Quaternion 부호와 무관.
- 결정: Pose Quaternion은 body·site 모두 `xmat → transforms.matrix_to_quat`로 `w ≥ 0` 정규형. 진단 `MjData`는 `Kinematics`가 하나 갖고 자체 lock으로 보호, 현재 상태는 `Simulation._copy_qpos`(sim lock)로 복사. 관절각을 주면 `qpos0`에 관절만 덮어씀. `mj_kinematics`(+Jacobian은 `mj_comPos`)만 호출. RUNNING 중 진단 허용(data-model 표).
- 결정: 시험 추가 사례 — 관절 한계 밖 `OUT_OF_RANGE`, base Jacobian = 0(경계), 결과 배열 읽기 전용, 현재 상태 사용. `Kinematics`를 `motionlab_core`에서 export(core-api 계약의 클래스).
- 다음: 장면 전환(T031) 구현 시 `Simulation._kinematics`를 새 모델로 다시 만들 것. 다음은 Phase 5(US3, T026~).

## 2026-12-14 15:40 · Claude Code · 실행 C T026–T028 멈춤 (US3 시험 먼저)
- 상태: 장면 fixture 25개(`tests/fixtures/scenes/`, valid 4·invalid 20·README)와 시험 2개(`tests/unit/test_scene_definition.py`, `tests/integration/test_scene_composition.py`) 작성, T026–T028 체크. 신규 55개 중 31 failed·11 errors(예상: 장애물 미지원, `Scene.collision_geoms`·`Simulation.switch_scene` 없음), 13 passed(장애물 없는 오류 사례·정규화 JSON). 전체 `pytest` 368 passed(기존 355 유지). 미커밋(마지막 커밋 `6080199`).
- 결정: 시험이 정한 field 경로 — 장애물은 `obstacles[i].<필드>`(알 수 없는 키는 `obstacles[i].<키>`, 빠진 키도 그 키), 이름 중복은 뒤에 나온 항목 `obstacles[1].name`, 예약 이름은 `.name`, shape `base_proxy`는 `.shape`, 초기 관절 상태 오류는 `initial_joint_positions`. 관절 한계 위반만 `compose_scene` 단계에서 거절(모델 필요), 나머지는 `load_scene`. 코드로 만든 `SceneDefinition`도 `compose_scene`에서 같은 규칙(이름·중복·예약 이름·size > 0)으로 거절.
- 결정: T030 API — `Scene.collision_geoms`: 충돌 geom(contype 또는 conaffinity ≠ 0)마다 하나, 항목은 `.name`·`.body`(body 이름, World는 `"world"`)·`.category`(`GeomCategory`). 장애물은 World body 직속 geom(body·joint 추가 없음), `geom_size` 앞 n칸 = size. tasks에 없는 시험 추가: tasks 외 fixture(알 수 없는 장애물 키, size 누락, position NaN, base_proxy 값 오류, 장면 이름 패턴), YAML 정수·실수 같은 ID, 무효 정의로 `switch_scene` 시 기존 장면·상태 유지, 전환 후 이전 snapshot `MODEL_SCENE_MISMATCH`, 전환 결과 = 새 Simulation(물리 상태·기구학).
- 결정: T036이 쓸 겹침 장면은 `valid_obstacle_overlaps_robot.yaml`(Home에서 로봇과 겹치는 구 `blocker`). 겹침 전제는 `mj_geomDistance < 0`으로 시험 안에서 확인.
- 다음: T029(`load_scene` 장애물 schema) → T030(합성·범주 표) → T031(`switch_scene`, `_kinematics` 재생성) → T032.

## 2026-12-14 16:00 · Claude Code · 실행 C T029–T032 멈춤 (Phase 5 끝)
- 상태: `scene.py`(장애물 schema·합성·충돌 형상 범주), `simulation.py`(`switch_scene`), `configs/scenes/three-obstacles.yaml` 작성, T029–T032 체크. US3 시험 55 passed(`test_scene_composition` 3회 반복 통과), 전체 `pytest` 410 passed. `three-obstacles@sha256:5cce7ba4bddf` 두 번 실행 동일, 기본 장면 ID `default@sha256:39cde05b94d9` 변화 없음. ruff는 환경에 없어 미실행. 미커밋(마지막 커밋 `cbbe6dc`).
- 결정: 장애물 검증 순서는 키 → 타입 → 이름(패턴·예약 이름) → shape(`base_proxy` 예약 → enum) → position → orientation → size(개수·유한·> 0), 이름 중복은 전체 항목 뒤. 같은 값 규칙을 `_check_definition`이 코드로 만든 정의에도 적용(`compose_scene` 진입 시). `compose_scene`도 `SceneDefinition`이 아니면 `INVALID_INPUT`.
- 결정: `CollisionGeom(geom_id, name, body, category)`를 `scene.py`에 둠(geom 번호 순, 이름 없는 로봇 충돌 형상은 `name=None`이라 US4 쌍 보고는 `geom_id`·`body`로 식별 가능). 범주: 이름 `pose_base_proxy` → base_proxy, 장애물 이름 → obstacle, World의 `floor` → floor, World 밖 → robot_link, 그 밖의 World 충돌 형상은 `RuntimeError`(원본 scene.xml이 바뀐 경우를 숨기지 않음).
- 결정: `switch_scene`은 lock을 잡은 채 PAUSED 확인 → 새 장면 합성 → `_install_locked`(model·data·주소·state size·`Kinematics` 교체 후 reset). 합성 실패 시 기존 장면·상태 유지. 이전에 얻은 `Kinematics` 객체는 이전 모델을 계속 참조(같은 로봇이라 결과는 같지만 `sim.kinematics`를 다시 얻는 것이 원칙, docstring에 적음).
- 다음: Phase 5 체크포인트 충족. 커밋 후 Phase 6(US4, T033~).

## 2026-12-14 15:55 · Claude Code · 실행 C T033–T037 멈춤 (US4 시험 먼저)
- 상태: 해석해 기준 `tests/reference/ref_geometry.py`, fixture 4개(`tests/fixtures/scenes/collision_{obstacle_contact,obstacle_near,obstacle_clear,thin_wall}.yaml`), 공용 도우미 `tests/integration/_collision_cases.py`, 시험 3개(`test_collision_policy.py`·`test_collision_state.py`·`test_collision_interval.py`) 작성, T033–T037 체크. 새 시험 3개는 수집 단계 ImportError(`motionlab_core.collision` 없음, 예상된 실패). 기존 410 passed. 미커밋(마지막 커밋 `39fefb2`).
- 결정(시험이 정한 `collision.py` API): `geom_labels(collision_geoms) -> {geom_id: label}` — 이름 있는 geom은 이름, 원본 로봇 형상은 `"<body>/<그 body 안 충돌 형상 순번>"`(예 `upper_arm_link/1`, 장애물 수와 무관). `classify_pairs(composed) -> PairTable(checked, allowed)`, 항목 `GeomPair(geom1_id, geom2_id, geom1, geom2, category)`(geom 번호 순, 허용 쌍은 `category=None`). 허용 = 인접 body 쌍(베이스 원통–shoulder 포함) + 베이스 원통–바닥. 같은 링크 안 두 형상은 쌍 아님. `CollisionChecker(composed, *, policy=None, current_qpos=None)` → `.pairs`·`.policy`·`check_state(q)`·`check_interval(q0, q1)`·`distance(a, b, q=None)`(순서 무관, 판정 대상 쌍만, 그 밖은 `INVALID_INPUT`; 독립 생성 시 현재 상태 = 장면 초기 상태). 거리 계산은 모듈 함수 `_geom_distance(m, d, g1, g2, distmax, fromto)`로 감싸 시험이 비유한 값을 주입. `Simulation.collision`은 `switch_scene` 뒤 새 장면을 따른다.
- 결정: 길이 0 구간 `sample_count = 1`, 그 밖은 `n + 1`. 한도 초과는 검사 0개(`checked_count = 0`). 비유한 거리는 margin 판정보다 먼저(`INCOMPLETE` 우선). `d = margin` 경계는 정책 주입(`margin_m = 측정 거리`)으로 확인. 금지 사례 관절각(기본 장면): self `[-1.57,-0.49,-0.56,1.12,-2.7,0]`, base `[-1.57,-0.5,2.81,-3.76,1.23,0]`, floor Home에서 shoulder_lift `-0.65` — 각각 그 범주만 margin 이내.
- 결정: 해석해 비교는 로봇 캡슐–구 장애물(닿음·근접·떨어짐), 캡슐–바닥(떨어짐·침투)을 checker로, 구–구·구–평면·상자–평면·상자–구(중심이 안·밖)는 판정이 쓰는 `_geom_distance`를 단독 모델에서 비교(로봇 형상은 캡슐·원통뿐이라 그 조합은 checker 쌍에 없음). scratch에서 6종 모두 `mj_geomDistance`와 1e-16 이내 일치 확인.
- 대기(사용자 확인): T036 문구는 "Home 최소 거리 쌍 = 베이스 원통–upper_arm_link"이지만 실측은 **바닥–shoulder_link 3.000 mm**(shoulder 캡슐 아래 끝, 어느 자세에서나 같음) < 베이스 원통–upper_arm 3.899 mm. 시험은 실측(바닥–shoulder_link)으로 씀. Home은 여전히 VALID지만 research R14의 "여유 약 1.9 mm"는 실제 1.0 mm. tasks.md T036 문구와 research R14 근거 갱신 여부 결정 필요.
- 다음: T038(쌍 분류) → T039(`check_state`·`distance`) → T040(`check_interval`, `Simulation.collision`).

## 2026-12-14 15:59 · Claude Code · 실행 C T038–T040 멈춤 (Phase 6 끝)
- 상태: `core/motionlab_core/collision.py`(쌍 분류·`CollisionChecker`), `Simulation.collision`, `motionlab_core.CollisionChecker` export 작성, T038–T040 체크. US4 시험 74 passed(판정 시험 3회 반복 통과), 전체 `pytest` 484 passed. quickstart §5 실행: `VALID`, 최소 거리 `floor`–`shoulder_link/0` 3.0 mm. ruff는 환경에 없어 미실행. 미커밋(마지막 커밋 `f9cd3e3`).
- 결정: 인접성은 `model.body_parentid`(부모–자식 body, World 제외)로 판단 — 베이스 원통(base body)–shoulder_link가 자연히 허용 쌍. 쌍 분류는 `CollisionChecker` 생성 시 한 번. 판정 전용 `MjData` + 자체 lock, 현재 상태는 `Simulation._copy_qpos`. `Simulation`은 정책을 생성 시 한 번 읽고 `_install_locked`에서 `CollisionChecker`를 새 모델로 다시 만든다(장면 전환 대응).
- 결정: 거리 `min(d, distance_report_max)`, 비유한 거리 또는 최근접점이 하나라도 있으면 `INCOMPLETE`(이때 `violations = ()`, `min_distance`는 유한한 쌍 중 최소). 구간 표본 `q0 + (k/n)(q1 − q0)`, 구간 전체를 lock 하나로 검사, 보간 표본은 관절 한계를 다시 검사하지 않음(끝점만 검사, 반올림 1 ulp 초과 방지).
- 수정: T035 시험 버그 — `contracts.BASE_PROXY`는 `BaseProxyGeometry`라 라벨 비교를 `BASE_PROXY.name`으로 바꿈.
- 대기(사용자 확인, 이전 항목에서 이어짐): Home 최소 거리 쌍이 실측 바닥–shoulder_link 3.0 mm인데 tasks.md T036 문구, research R14 근거("여유 약 1.9 mm"), quickstart §5 기대 설명("베이스 원통–upper_arm_link 약 3.9 mm")은 베이스 원통–upper_arm 기준. 세 곳 갱신 여부 결정 필요.
- 다음: Phase 6 체크포인트(US1–US4 통과) 충족. 커밋 후 Phase 7(US5, T041~).

## 2026-12-14 16:05 · Claude Code · Home 최소 거리 설명 정정 (대기 해소)
- 상태: 사용자 승인으로 tasks.md T036 문구, research R14 margin 근거, quickstart §5 기대 설명을 실측(Home 최소 거리 쌍 바닥–shoulder_link 3.000 mm, margin 여유 약 1.0 mm)으로 고침. 코드·시험 변경 없음. 미커밋(마지막 커밋 `0f61a96`).
- 결정: research §확인한 환경과 모델 사실 표(베이스 원통 합성 결과)의 베이스 원통–upper_arm 0.003899 m 기록은 사실이라 그대로 둠. margin 0.002 m 값은 바꾸지 않음(Home 유효 유지).
- 다음: Phase 7(US5, T041~).

## 2026-12-14 16:17 · Claude Code · 실행 C T041–T044 멈춤 (US5 시험 먼저)
- 상태: 기준 중력 토크(`ref_kinematics.py`에 질량·COM·`<option gravity>` 파싱, `ref_com_jacobians`, `ref_gravity_torque`), fixture `contact_block_in_reach.yaml`, 시험 3개(`test_actuation_forces`·`test_dynamics`·`test_contacts`) 작성, T041–T044 체크. 새 시험 84 failed·8 errors 모두 `Simulation`에 `actuator_targets`·`set_actuator_targets`·`apply_external_force`·`dynamics`·`contacts`가 없어서 생긴 AttributeError(예상), 3 passed(계약 타입 길이 검사·코드 구분). 기존 484 passed 유지(전체 487 passed). 미커밋(마지막 커밋 `e3afd18`).
- 결정(시험이 정한 API 뜻): `set_actuator_targets`는 `ActuatorTargets`만 받고(아니면 `INVALID_INPUT`), 비유한 `NON_FINITE`, `ctrlrange` 밖 `OUT_OF_RANGE`(경계값 허용), 거절 시 기존 목표 유지. `apply_external_force`는 로봇 링크 body만(`world`·장애물 이름·없는 이름 `INVALID_INPUT`), 같은 body에 다시 적용하면 누적(`xfrc_applied +=`). RUNNING 중 둘 다 허용.
- 결정: `Dynamics`는 강체 식 `M q̈ + bias = τ`만 다룸(구동기·외력·접촉·한계 제약 제외) — `inverse = M q̈ + bias`, `forward = M⁻¹(τ − bias)`. `gravity_force`는 bias 부호(속도 0의 bias, 정지 유지 토크 `−Σ J_comᵀ m g`). `terms` 인수 `None`은 각각 현재 상태, `inverse`·`forward`의 `None`은 `INVALID_INPUT`. 오류 코드는 길이 `DIMENSION_MISMATCH`·비유한 `NON_FINITE`·관절 한계 `OUT_OF_RANGE`·변환 불가 `INVALID_INPUT`.
- 결정: `Contact.geom1/geom2`는 `collision.geom_labels` 이름(판정 보고와 같은 규칙), `category`는 그 쌍의 `PairCategory` 값 문자열, 허용 접촉 쌍이면 `"allowed"`. 접촉력 일관성은 공개 `kinematics`의 body 원점 Jacobian을 접촉점으로 옮긴 `Σ (J2 − J1)ᵀ f`와 `efc_type` 접촉 행의 `efc_Jᵀ efc_force` 비교.
- 실측(scratch): 목표 응답 오차비 0.0063(< 0.5), 기준 중력 토크 대 `qfrc_bias` 2.7e-14 N·m, COM Jacobian 3.9e-16, 접촉 장면 2.0 s 뒤 wrist_2_link(geom1)–`block`(geom2) 1개, 법선력 332 N, `Σ Jᵀf` 대 `qfrc_constraint` 2.8e-14 N·m.
- 다음: T045(구동·외력) → T046(`dynamics.py`; 주의: `forward`에 `qfrc_applied`+`mj_forward`를 쓰면 affine 액추에이터 힘(ctrl=0에서도 bias 항)과 제약이 섞여 왕복이 수백 rad/s² 어긋남을 확인 → `mj_solveM`으로 `M⁻¹(τ − bias)` 계산 권장) → T047(`contacts()`).

## 2026-12-14 16:24 · Claude Code · 실행 C T045–T047 멈춤 (Phase 7 끝)
- 상태: `simulation.py`(구동 목표·외력·`contacts()`·`dynamics` 속성), 새 `dynamics.py`(`Dynamics`), `motionlab_core.Dynamics` export 작성, T045–T047 체크. US5 시험 95 passed, 전체 `pytest` 579 passed(2회). 실측: 중력 토크 대 기준 2.1e-14 N·m, 역→순 왕복 1.8e-15 rad/s², 접촉 `Σ Jᵀf` 대 엔진 2.8e-14 N·m(wrist_2_link/0–block, 법선력 332 N). 미커밋(마지막 커밋 `6d3e157`).
- 결정: `contacts()`는 현재 적분 상태(`mjSTATE_INTEGRATION`, 구동 입력·외력·warmstart 포함)를 접촉 전용 `MjData`에 복사해 `mj_forward`로 계산. `mj_step` 뒤 시뮬레이션 `MjData`의 `contact`·`efc_*`는 적분 전 자세 값이라 현재 자세 Jacobian과 wrist_2에서 4.1e-4 N·m 어긋났음. `step()`에 `mj_forward`를 붙이는 안은 step 비용 증가와 US1 동작 변경이라 택하지 않음.
- 수정: T044 시험의 엔진 기준값이 `sim._data`(적분 전 자세)를 읽던 것을, snapshot을 새 `MjData`에 넣고 `mj_forward`한 값으로 바꿈(비교 대상을 같은 현재 상태로 맞춤, 허용차 변경 없음).
- 결정: `Dynamics`는 `mj_kinematics`→`mj_comPos`→`mj_makeM`→`mj_factorM`, bias는 `mj_comVel`→`mj_rne(flg_acc=0)`, inverse는 `mj_mulM`+bias, forward는 `mj_solveM`. `set_actuator_targets`의 `ctrlrange` 검사는 sim lock 안(장면 전환과 경합 방지).
- 참고: `joint_state().accelerations`(`qacc`)도 같은 이유로 마지막 step의 적분 전 값이다(US1 기존 동작, 이번 범위 밖).
- 다음: Phase 7 체크포인트(US1–US5 통과) 충족. 커밋 후 Phase 8(US6, T048~).

## 2026-12-14 16:40 · Claude Code · 실행 C T048–T051 멈춤 (US6 시험 먼저)
- 상태: fixture `tests/fixtures/runs/`(valid, valid_full, invalid 5종, README), `tests/unit/test_run_config.py`, `tests/integration/test_recording.py`, `tests/integration/test_cli.py` 작성, T048–T051 체크. 새 시험은 `RunConfig`·`load_run_config`·`motionlab_core.recording`·`motionlab_core.run`이 없어 수집 오류 2개(test_run_config·test_recording)와 CLI 7 failed(`No module named motionlab_core.run`) — 예상대로. 기존 579 passed 유지. ruff 미실행(환경에 없음). 미커밋(마지막 커밋 `09d0afd`).
- 결정(사용자가 추천안으로 위임): 설정 안의 상대 경로는 설정 파일이 있는 폴더 기준(작업 폴더와 무관). `Simulation.close()`의 model/data 해제는 T058 범위로 두고, US6은 기록기가 Simulation 참조를 놓는 것까지만 확인.
- 결정(시험이 정한 API 뜻): `load_run_config(path) -> RunConfig`(경로는 절대 경로 `Path`, `actuator_targets`는 6개 float 튜플 또는 None, `source`는 설정 파일 절대 경로). 목표 범위는 `load_run_config`가 원본 로봇 `ctrlrange`(`load_robot_model().ctrl_ranges`)로 검사해 `INVALID_CONFIG`(`field` `actuator_targets[i]`, 경계값 허용) — 계획의 "장면 합성 뒤 검사"보다 단순하고 로봇 모델은 장면과 무관하게 고정이라 이렇게 정함. bool은 정수·실수로 받지 않음, 빈 경로 문자열 거절.
- 결정: `execute_run(config, *, on_step=None) -> RunResult(run_id, run_dir, status, error_code)`. `on_step(k)`는 k번째 step(1부터) 직후. 일반 예외는 기록 후 `failed` 결과 반환(`error_code`는 `CoreError`면 코드, 아니면 예외 클래스 이름), `KeyboardInterrupt`는 기록 후 다시 올림, 기록 폴더 생성 실패는 `CoreError(RECORD_WRITE_FAILED)`. 시계열 행은 step 0(초기 상태)과 `timeseries_every` 배수 step. `SUMMARY_COLUMNS`·`TIMESERIES_COLUMNS` 순서는 계약 표 순서. `rss_peak_mib ≥ rss_end_mib`. `git_dirty` ∈ true/false/unknown.
- 결정(CLI): 설정 오류 2(stderr에 `INVALID_CONFIG`, 폴더 없음), 기록 실패 1(stderr에 `RECORD_WRITE_FAILED`), 정상 0(stdout에 기록 폴더 경로). 쓰기 불가 폴더는 "output_dir 자리에 일반 파일"로 만듦(root·Windows 권한과 무관).
- 다음: T052(`RunConfig`) → T053(`recording.py`) → T054(`run.py`) → T055(`configs/runs/example.yaml`) → T056(conftest 세션 기록).

## 2026-12-14 16:47 · Claude Code · 실행 C T052–T056 멈춤 (Phase 8 끝)
- 상태: `config.py`(`RunConfig`·`load_run_config`), 새 `recording.py`(`execute_run`·`RunRecorder`·`ResourceMeter`·`environment_info`·`write_summary`), 새 `run.py`(CLI), `configs/runs/example.yaml`, `tests/conftest.py`(`--motionlab-record-dir`) 작성, T052–T056 체크. 전체 `pytest` 633 passed(579 + US6 54), US6 시험 재실행 54 passed. CLI 수동 확인: example.yaml 종료 0(run.log·config.yaml·summary.csv), `invalid_unknown_key.yaml` 종료 2. 세션 기록 확인: 쓰기 가능 폴더에 summary.csv, 쓰기 불가 경로면 종료 1. ruff 미실행(환경에 없음). 미커밋(마지막 커밋 `acdf884`).
- 결정: 진행은 실행 스레드 없이 `step(1)` 반복(결정성). `resources_released`는 실행 스레드 없음(`sim._thread is None`)·기록 파일 핸들 모두 closed·Simulation 참조 해제(`weakref` + `gc.collect()`) 모두 참일 때 true. scratch에서 Simulation 참조를 일부러 남기면 false가 되는 것 확인. CPU는 실행 시작 대비 증가분, 최대 RSS는 시작·100 step마다·끝에서 잰 값의 최대(psutil은 Linux 최대값 없음). 부동소수 셀은 `repr`(왕복 가능). integrator·solver는 MuJoCo enum 이름에서 접두어를 뗀 소문자(`implicitfast`, `newton`).
- 결정: 설정·장면·충돌 정책 오류(`INVALID_CONFIG`·`INVALID_SCENE`)는 폴더 생성 전에 올리고 CLI 2, 그 밖의 `CoreError`·실패·중단은 1. 세션 기록 열은 요약 열 중 세션에 해당하는 항목 + `tests_passed`·`tests_failed`·`tests_errors`(setup·teardown 실패)·`tests_skipped`, 상태는 pytest 종료 코드 OK→completed, INTERRUPTED→interrupted, 나머지 failed(error_code는 ExitCode 이름). 세션 기록 실패는 세션 종료 코드를 1로 바꿈.
- 결정: example.yaml의 `output_dir`은 저장소 루트 `runs/`(`../../runs`)로 두고 `.gitignore`에 `/runs/`(루트 고정, `configs/runs/`·`tests/fixtures/runs/`는 무시되지 않음) 추가. quickstart §4의 fixture 이름을 실제 이름 `invalid_unknown_key.yaml`로 고침.
- 다음: Phase 8 체크포인트(전체 user story 통과) 충족. 커밋 후 Phase 9(T057~). 성능 기준선 `baseline/core-foundation/` 기록(quickstart §2)은 Phase 9 task에서 다룸.

## 2026-12-14 16:55 · Claude Code · 실행 C T057–T058 멈춤
- 상태: `tests/integration/test_error_coverage.py`(T057, 8 passed)와 `tests/integration/test_resource_cleanup.py`(T058, 31 passed)를 작성하고, T058이 요구하는 `Simulation.close()` 자원 해제를 구현했다. T057·T058 체크. 전체 `pytest` 672 passed(633 + 39). T058 시험은 구현 전에 25 failed(예상대로)였다. ruff는 환경에 없어 실행하지 않았다. 미커밋(마지막 커밋 `6aca769`).
- 결정(사용자 선택, 대기 해소): `close()` 뒤 동작. `SimulationStatus.CLOSED`를 추가했다. `close()`는 실행 스레드를 멈추고 `_model`·`_data`·`_contact_data`·`Kinematics`·`Dynamics`·`CollisionChecker` 참조를 놓으며, 여러 번 불러도 된다. 그 뒤 `status`·`close()`를 뺀 모든 메서드·속성(`pause` 포함)은 `INVALID_STATE`다. 밖에서 얻어 둔 진단 객체도 현재 상태를 읽으려 하면 `INVALID_STATE`다(`_copy_qpos`·`_copy_state` 가드). data-model §SimulationStatus 표와 core-api `close` 줄에 반영했다.
- 결정(시험): T057은 SC-008 6종마다 대표 사례 하나로 코드가 일치하고 서로 다름을 본다. 세부 경우는 기능별 시험이 맡는다. T058의 Simulation 해제 확인은 객체가 살아 있는 채로 MjModel·MjData weakref가 죽는지 보므로, 기존 `execute_run`의 Simulation 전체 weakref 판정보다 강하다. 기록 파일은 `psutil.open_files()`로 정상·실패·중단 경로와 `RunRecorder` 단독 경로를 본다.
- 다음: T062(등록부 시험, [P]) → T059(전체 검증·quickstart) → T060(기준선; `baseline/` 커밋 여부 확인 필요) → T061.

## 2026-12-14 17:09 · Claude Code · 실행 C T059–T062 멈춤 (Phase 9 끝, 전체 task 체크)
- 상태: 사용자 요청대로 T062 → T059 → T060 → T061 순서로 진행했고 모두 체크했다. 전체 `pytest` 689 passed(672 + T062 17). ruff는 환경에 없어 실행하지 않았다. 미커밋(마지막 커밋 `1b5255d`).
- T062: `tests/unit/test_field_units.py`. 숫자 필드는 `typing.get_type_hints`로 `np.ndarray`·`float`와 그 Optional만 고른다. 등록표와 숫자 필드가 일대일로 맞고, 5개 타입 값이 data-model 값(출처 주석)과 같다. 등록표는 고칠 것이 없었다.
- T059 quickstart 결과:
  - §1: 689 passed.
  - §2: T060으로 실행했다.
  - §3: 종료 0. run.log·config.yaml·summary.csv가 생겼고, 두 번 실행한 `final_q1–6`·`sim_time_end_s`가 같다(2.0000000000000013 s). `timeseries: true`(scratchpad 설정)면 timeseries.csv가 1002줄(머리글 + step 0–1000)이다.
  - §4: 종료 2, `INVALID_CONFIG`, 기록 폴더를 만들지 않았다.
  - §5: 직접 실행해 확인했다. 장면 ID, 0.0, Home TCP Pose, `VALID`.
  - §6: 3 passed.
  - 예상과 다른 점은 없다.
- T060: `baseline/core-foundation/20261214T080829Z-81c4f0/summary.csv`를 남겼다. 사용자 결정에 따라 저장소에 커밋한다. 측정값: wall 34.1 s, CPU user 24.75 s / system 6.01 s, RSS peak 691 MiB / end 411 MiB, 689 passed. `git_dirty=true`인 것은 T062 시험과 tasks.md가 아직 커밋되지 않아서다. Core 코드는 `1b5255d`와 같다.
- T061: 관문 7개 모두 PASS이고 `plan.md`는 고치지 않았다.
  - IV: core import는 MuJoCo·NumPy·PyYAML·psutil·표준 라이브러리뿐이고, SciPy는 core에서 쓰지 않는다.
  - VI: `secrets`는 RunId 접미사에만 쓰고 시뮬레이션 난수가 아니다.
  - VII: `close()`의 `CLOSED`·참조 해제로 근거가 오히려 강해졌다.
  - II: §6 시험으로 확인했다.
- 다음: 모든 task를 체크했으므로 converge를 제안한다. 로드맵 진행 상태 갱신은 docflow Update로 안내한다.

## 2026-12-14 17:27 · Claude Code · T060 기준선 재기록, quickstart §2 명령 정정
- 상태: T062를 `5563f36`으로 커밋했다. 이전 기준선(`git_dirty=true`)을 지우고 다시 기록했다: `baseline/core-foundation/20261214T082637Z-380fbb/summary.csv`(`git_commit=5563f36`, `git_dirty=false`). 측정값: wall 35.6 s, CPU user 25.1 s / system 6.74 s, RSS peak 721 MiB / end 438 MiB, 689 passed.
- 발견: `pytest --motionlab-record-dir baseline/core-foundation`(띄어 쓴 형태)는 기록 폴더가 이미 있으면 `unrecognized arguments`로 실패한다. pytest가 처음 conftest를 찾을 때 옵션 값을 시험 경로로 읽어 `tests/conftest.py`를 불러오지 않기 때문이다. 처음 기록할 때는 폴더가 없어서 통과했다. `--motionlab-record-dir=<dir>` 형태는 항상 동작한다.
- 수정: quickstart §2, run-config-and-records.md §pytest 세션 기록, `tests/conftest.py` docstring의 명령을 `=` 형태로 바꾸고 이유를 적었다. 동작 코드는 바꾸지 않았다. tasks.md T060 문구는 기록으로 남겨 두고 고치지 않았다.

## 2026-12-14 17:31 · Claude Code · converge 멈춤
- 상태: converge를 실행했다. 확인 범위는 다음과 같다.
  - spec: FR-001–FR-029, SC-001–SC-011, US1–US6 인수 시나리오 33개, Edge Cases 8개
  - plan 결정: 구조, 의존성, 계약 파일
  - 헌법 원칙: I–VII
- 결과: 발견 1건(contradicts 1, MEDIUM). `tasks.md`에 Phase 10: Convergence를 만들고 T063을 덧붙였다. 코드는 바꾸지 않았다.
- F1: `contracts/core-api.md §실행과 기록`의 `RunRecorder(config, simulation)` 컨텍스트 매니저와 `sample()` 계약이 실제 API와 어긋난다. 실제 API는 `RunRecorder(config)`의 `open`·`log`·`timeseries_row`·`close`·`write_summary`와 `execute_run`·`RunResult`이고, US6 시험이 이 API를 고정한다. `execute_run`·`RunResult`는 계약에 없다.
- 그 밖에 확인한 것: transforms 함수 17개, Kinematics·Dynamics·CollisionChecker 시그니처, 구간 검사 edge case(길이 0, 무효 끝점, 표본 한도), seed(설정·config.yaml 사본에 기록), FR-002(core에 Home·한계 값을 직접 쓰지 않음). 차이는 없었다.
- 다음: 실행 C T063. 추천은 계약 문서를 코드에 맞추는 쪽이다.

## 2026-12-14 17:34 · Claude Code · 실행 C T063 멈춤 (Convergence 끝)
- 상태: `contracts/core-api.md §실행과 기록`을 실제 API에 맞췄다. 반영한 것은 `motionlab_core.config.load_run_config`, `motionlab_core.recording.execute_run`·`RunResult`, `RunRecorder(config)`의 `open`·`log`·`timeseries_row`·`close`·`write_summary`, 오류·종료 경로와 summary를 마지막에 쓰는 순서다. T063을 체크했다. 코드와 시험은 바꾸지 않았다. 관련 시험(recording·cli·resource_cleanup·run_config)을 다시 실행해 통과했다. 미커밋(마지막 커밋 `232b241`).
- 결정(사용자 선택): 계약 문서를 코드에 맞춘다. US6 시험이 실제 API를 고정하고 있고, summary를 마지막에 쓰는 순서가 SC-009 확인과 맞기 때문이다.
- 다음: tasks.md의 task가 모두 체크됐다. 확인을 원하면 converge를 다시 실행한다. 로드맵 진행 상태는 docflow Update로 갱신한다.

## 2026-12-14 17:36 · Claude Code · converge 재실행 멈춤 (push 안 함)
- 상태: converge를 다시 실행했다. 이번에는 지난 범위에 더해 아래를 확인했다.
  - scene-schema·collision-policy 계약과 코드
  - plan 구조에 적힌 파일이 실제로 있는지
  - 예시 장면 두 개(default, three-obstacles)를 실제로 불러오는지
- 결과: 발견 1건(contradicts, LOW). `tasks.md`에 Phase 11: Convergence를 만들고 T064를 덧붙였다. 코드는 바꾸지 않았다.
- F1: `plan.md §설계 요약`과 `research.md R7`은 수명주기 상태가 `PAUSED`·`RUNNING` 두 가지라고 적고 있다. T058에서 사용자 결정으로 추가한 `CLOSED`(data-model·core-api에는 반영함)가 빠져 있다.
- 사용자 지시("문제가 발견되면 push하지 않음")에 따라 push하지 않았다. 미커밋(마지막 커밋 `015f276`).
- 다음: 실행 C T064 → converge → 이상이 없으면 push.

## 2026-12-14 17:37 · Claude Code · 실행 C T064 멈춤
- 상태: `plan.md §설계 요약`의 수명주기 설명과 `research.md R7` Decision에 `CLOSED` 상태(close() 동작과 그 뒤 호출 규칙)를 넣고, 동작표 정의 위치로 data-model §SimulationStatus를 가리켰다. T064를 체크했다. 문서만 바꿨으므로 시험은 실행하지 않았다. 미커밋(마지막 커밋 `1d8495f`).
- 다음: converge → 이상이 없으면 push(사용자 지시).

## 2026-12-14 17:38 · Claude Code · converge 재실행: 수렴, push
- 상태: converge를 다시 실행했고 발견이 0건이어서 `tasks.md`를 바꾸지 않았다.
  - T063·T064 반영 뒤 spec·plan·research·계약 문서에 낡은 수명주기·RunRecorder 서술이 남지 않았다.
  - 띄어 쓴 형태 `--motionlab-record-dir`는 tasks.md의 완료된 T060 문구에만 남아 있다(기록 보존).
  - 전체 `pytest` 689 passed. 체크리스트 2개에 미체크 항목 없음.
- 참고(발견 아님): plan.md 구조도의 `.gitignore` 주석은 `/runs/`·`third_party/` 항목을 나열하지 않는다. 설명용 주석이라 task로 만들지 않았다.
- push: 사용자 지시("이상 없으면 push")에 따라 `001-core-foundation`을 origin에 push했다(`da1f11d..842d129`, 커밋 25개). 커밋 메시지에 도구 표기가 없음을 확인했다.
- 다음: PR 생성·검토. 로드맵 1단계 진행 상태는 docflow Update로 갱신한다.

## 2026-12-14 17:50 · Claude Code · PR #1 code review 반영
- 상태: /ship의 code review(high) 결과 10건을 코드와 대조했다. 실제 문제 7건 중 6건은 코드를 고쳤고, 1건(잘린 거리의 points)은 문서에 적었다. 전체 `pytest` 695 passed(689 + 회귀 시험 6). 실제 Ctrl+C 시험은 수정을 되돌리면 실패하는 것까지 확인했다.
- 수정:
  - 합성 단계 장면 오류(관절 한계, 원본 geom 이름과 장애물 이름 중복)를 기록 폴더 생성 전에 `INVALID_SCENE`으로 거절한다(CLI 2).
  - 장애물 이름이 원본 geom 이름과 겹치면 `obstacles[i].name` `INVALID_SCENE`. 합성 실패는 `INVALID_SCENE`으로 감싼다.
  - `obstacles`가 null이 아닌 잘못된 빈 값이면 거절한다.
  - 중단 예외의 traceback을 로그에 남긴 뒤 끊어, `mj_step` 안에서 Ctrl+C가 나도 `resources_released=true`가 된다.
  - 환경 정보와 측정 시작을 기록 폴더 생성 전으로 옮겼다.
  - `Simulation(scene, *, collision_policy=None)`을 추가해 실행 설정의 정책이 실제 판정에 쓰이게 했다(core-api 반영).
  - data-model과 contracts에 거리가 잘린 쌍의 `points`는 0이며 의미가 없다고 적었다.
- 그대로 둔 것:
  - lock 공정성: 실측 결과 `joint_state` 대기가 최대 1.2 ms였다.
  - 원본 자산이 없을 때 CLI traceback: 설정 오류가 아니고 종료 코드는 1이다.
- 해소(사용자 결정, 문서화): step 직후 `joint_state().accelerations`가 한 step 늦은 값(적분 전 상태의 `qacc`)이라는 점을 data-model §JointState, `contracts.py` 주석, `Simulation.joint_state` docstring에 적었다. 동작은 바꾸지 않았다.
