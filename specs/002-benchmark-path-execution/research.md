# Research: Benchmark 및 경로 실행 (benchmark-path-execution)

**Date**: 2026-12-14 | **Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

이 문서는 plan의 Technical Context에서 정해야 했던 항목과 그 근거를 모은다. 1단계 결정(`specs/001-core-foundation/research.md`)은
다시 쓰지 않고 R 번호로 가리킨다(예: 001 R6). 값 상태는 docflow 규칙을 따른다: `확정`(사용자가 정함), `제안`(사용자 승인 전).

## 확인한 환경

- 1단계와 같다: motionlab conda 환경 `/home/seolj/miniforge3/envs/motionlab/bin/python`, Python 3.14.8, MuJoCo 3.17.0,
  NumPy 2.4.6, SciPy 1.18.1, PyYAML 6.0.3, psutil 7.2.2(001 §확인한 환경). 새 의존성은 없다. Benchmark 판독에는 표준 라이브러리
  `json`·`hashlib`만 쓴다.
- Benchmark 원본: `../robot-control-playground/experiment/E01/compound-self-obstacle-independent-replacement/U0-U8-20261122-01/`
  (저장소 루트 기준 상대 경로). manifest `dataset-manifest.v6.lock.json`의 SHA-256은
  `94b5543317f76210e8542416c3ed39659ed6adf3239f5db6d9e9d9ca01be9b6b`(같은 폴더 `results.md` §U7 발행·로더).

## R1. Benchmark 원본 판독과 접근 범위

- **Decision**: 원본은 manifest를 명시 경로로 받아 읽고, 각 원본 파일의 SHA-256을 manifest 값과 대조한 뒤 **공개 필드만** 투영한다.
  투영 규칙은 원본 폴더의 발행 판독기 `load_revised.py`와 같다. 성능 사례 공개 필드는 `scene_id`, `split_id`, `construction_style`,
  `scene`, `scene_hash`, `q_start`, `q_goal`, `start_hash`, `goal_hash`, `model_id`, `model_hash`, `collision_policy_id`,
  `collision_policy_hash`, `task`와 manifest의 `evaluation_type`이다. 기능 사례 공개 필드는 `case_id`, `family`, `scene`, `q_start`,
  `q_goal`, `q_rad`, `status`, `bracket_rad`, `bracket`, `threshold_m`, `distances_m`, `statuses`, `min_distance_m`, `collision`이다.
  금지 키(`seed`, `seeds`, `p0`, `p1`, `witness`, `anchors`, `verification`, `proof`, `generation`, `parent`, `source`)가 투영 결과에
  남으면 판독을 실패시킨다. 대상은 `split_id = DEV` 성능 사례 20개와 기능 사례 16개다(spec FR-007).
  판독 실패는 두 수준으로 나눈다. manifest 파일이 없거나 SHA-256이 승인 값과 다르면 승인 기록 자체를 믿을 수 없으므로 어떤 사례도
  변환하지 않고 오류로 끝낸다(출력 파일을 쓰지 않음). manifest는 맞는데 개별 원본 파일이 없거나 SHA-256이 manifest 값과 다르면 그
  사례만 변환하지 않고 `EXCLUDED`(`SOURCE_MISSING` 또는 `SOURCE_HASH_MISMATCH`)로 기록하고 나머지 사례는 계속한다(spec Edge Cases).
  제외한 사례도 `cases.yaml`·`revalidation.csv`에 행을 남겨 추적 기록 100%를 지킨다(spec SC-002).
- **Rationale**: `kickoff/benchmark-path-execution.md §넘길 메모`가 공개 장면·시작/목표 관절 상태·기대 결과만 쓰라고 정했다
  (`docs/requirements.md CON-004`). 발행 판독기와 같은 규칙을 쓰면 원본 저장소가 승인한 공개 범위와 어긋나지 않는다.
  `private/`, `performance/`, 생성·검증 기록 파일은 열지 않는다.
- **Alternatives considered**: 원본 판독기 `load_revised.py`를 그대로 import — 다른 저장소 코드에 실행 시점 의존이 생기고, 그 파일이 바뀌면
  재현성이 깨진다. 기각. 성능 60개 전체 — 사용자가 DEV 20 + 기능 16으로 정했다(spec Clarifications 전 specify 답).

## R2. 변환 규칙 (E1-C0-scene/1 → MotionLab 장면 정의)

- **Decision**:
  - 장면 이름: 원본 `scene_id`·`case_id`를 소문자로 바꾸고 `[a-z0-9_-]` 밖의 문자는 `-`로 바꾼다(001 data-model §SceneDefinition).
    원본 ID는 추적 기록에 그대로 둔다.
  - 장애물: 원본 `obstacles[i]`의 `name`·`type`·`pos`·`quat`·`size`를 `Obstacle(name, shape, position, orientation, size)`에 1:1로 옮긴다.
    `type`은 `box`·`cylinder`만 나온다(DEV 16개, 기능 5개 확인). `size`는 MuJoCo 반크기 규약(box `[hx, hy, hz]`, cylinder
    `[radius, half_length]`)으로 001 형식과 같다. 단위·Quaternion 순서(`w, x, y, z`)도 같아 수치 변환은 하지 않는다.
    그 밖의 `type`이 나오면 그 사례는 `제외`(사유 `UNSUPPORTED_SHAPE`).
  - 베이스 원통: 원본 `scene.geometry.base_proxy`의 크기·로컬 위치·로컬 Quaternion이 `docs/architecture.md §구성요소 간 약속`
    베이스 충돌 형상과 같은지 확인만 하고, 값은 Core 상수를 쓴다. 다르면 그 사례는 `제외`(사유 `BASE_PROXY_MISMATCH`).
  - 원본 로봇 충돌 형상(`scene.geometry`의 링크 geom)과 Core가 합성한 로봇 충돌 형상의 종류·크기·로컬 위치를 대조해 결과를 기록한다
    (모델 동일성 확인). 다르면 `제외`(사유 `MODEL_GEOMETRY_MISMATCH`).
  - 장면이 없는 기능 사례(`EDGE-HIT-SELF-*`, `EDGE-HIT-FLOOR-*`, `NEAR-CONTACT-SELF/FLOOR/BASE`)는 장애물 없는 장면으로 변환한다.
  - 관절 상태: `q_start`·`q_goal`·`q_rad`·`bracket`은 rad, 원본 관절 순서 그대로다. 관절 한계를 벗어난 값은 변환하되 Core 입력 검증이
    `OUT_OF_RANGE`로 거절하는지를 재검증 항목으로 둔다(`INVALID-START-bounds` 등).
- **Rationale**: 원본 장면 형식이 001 장면 형식과 같은 규약을 쓰므로 수치 변환 없이 옮길 수 있고, 변환 근거가 단순해 추적이 쉽다
  (`docs/requirements.md FR-006`).
- **Alternatives considered**: 원본 geometry 전체를 MJCF로 재구성 — 원본 Menagerie 정본을 두고 두 번째 모델을 만드는 셈이라
  `docs/decisions.md DEC-001`과 어긋난다. 기각.

## R3. 재검증 항목과 원본 기대 결과의 비교

- **Decision**: 사례마다 아래를 1단계 Core와 충돌 정책 `collision-policy/1`로 계산하고, 원본에 기대 결과가 있는 항목만 비교한다.

  | 원본 | 재검증 항목 | 원본 기대 결과 | 비교 규칙 |
  | --- | --- | --- | --- |
  | 성능 사례 | 장면 합성, 시작·목표 상태 판정, 시작–목표 직접 구간 판정 | 시작·목표가 유효한 계획 문제(Benchmark 전제). 직접 구간은 기대 결과 없음 | 시작·목표 판정이 `VALID`이면 일치. 직접 구간은 비교하지 않고 기록만 한다 |
  | `EDGE-HIT-*` | 시작·목표 상태, 직접 구간 | `rejected_collision`, 첫 충돌 위치 `fraction`, 형상쌍 범주 | 구간 판정 `INVALID`이고 첫 무효 표본의 형상쌍 범주가 원본 범주 중 하나이면 일치. `fraction`과 거리 값은 기록만 한다(표본 정책이 달라 같은 값을 기대하지 않는다) |
  | `INVALID-START/GOAL-bounds` | 시작·목표 입력 검증 | `invalid_endpoint` | Core가 `OUT_OF_RANGE`로 거절하면 일치 |
  | `INVALID-START/GOAL-collision` | 시작·목표 상태 판정 | `invalid_endpoint` | 해당 끝점 판정이 `INVALID`이면 일치 |
  | `NEAR-CONTACT-*` | `q_rad`·`bracket` 상태 판정 | 원본 정책 문턱값 `threshold_m` 기준 `statuses` | 원본 문턱값(`1e-5 m`)과 Core margin(`0.002 m`, 001 R14)이 달라 판정이 다를 수 있다. 같으면 일치, 다르면 불일치(사유 `POLICY_THRESHOLD_DIFFERS`) |

  비교 상태는 `MATCH`(일치) · `MISMATCH`(불일치) · `EXCLUDED`(제외) · `INCOMPLETE`(검증 미완료) 네 가지다. 불일치는 사유 코드와 차이 내용을
  남기고, 기대값이 필요한 합격 시험과 정상 재생 후보에서 뺀다. Core 결과를 새 기대값으로 쓰지 않는다(spec FR-005, 헌법 III).
  사례마다 아래 순서로 처음 해당하는 상태 하나를 붙인다.

  | 순서 | 상태 | 조건 | 사유 코드 |
  | --- | --- | --- | --- |
  | 1 | `EXCLUDED` | 판독·변환 또는 재검증 입력 확인에서 빠져 판정하지 않음 | `SOURCE_MISSING`·`SOURCE_HASH_MISMATCH`(R1), `BASE_PROXY_MISMATCH`·`MODEL_GEOMETRY_MISMATCH`·`UNSUPPORTED_SHAPE`(R2), `MISSING_REQUIRED_FIELD`·`INVALID_SCENE`·`INVALID_JOINT_VALUE`([Benchmark 계약](contracts/benchmark-trace.md)) |
  | 2 | `INCOMPLETE` | 위 표에서 비교에 쓰는 Core 판정 중 하나라도 `INCOMPLETE`(구간 표본 한도 초과, 비유한 거리) | `CORE_CHECK_INCOMPLETE`(Core 쪽 미완료 사유를 `difference`에 적음) |
  | 3 | `MISMATCH` | 비교 규칙 중 하나라도 맞지 않음 | 비교 항목별 사유(`ENDPOINT_INVALID_UNDER_CORE_MARGIN`, `POLICY_THRESHOLD_DIFFERS` 등) |
  | 4 | `MATCH` | 비교 규칙이 모두 맞음 | 없음 |

  비교하지 않고 기록만 하는 항목(성능 사례의 직접 구간)이 `INCOMPLETE`여도 상태는 바뀌지 않는다. 그 사례는 직접 구간이 `VALID`가 아니므로
  정상 재생 후보가 되지 않는다.
- **Rationale**: 원본은 자체 충돌 정책(`collision_policy_id` `f3cef316…`)으로 만들어졌고 문턱값·표본 정책이 Core와 다르다. 판정 종류와
  형상쌍 범주는 정책과 무관하게 비교할 수 있지만, 첫 충돌 비율·거리는 표본 정책에 따라 달라지므로 비교 대상에서 뺀다.
  `docs/decisions.md DEC-004`에 따라 Core 판정 기준은 바꾸지 않는다.
- **Alternatives considered**: `fraction`을 허용차 안에서 비교 — 허용차의 근거가 없고, 표본 정책 차이를 허용차로 덮게 된다. 기각.

## R4. 사전 탐색 결과 (참고용, 시험 기대값 아님)

plan 작성 중 DEV 20개를 Core로 한 번 판정해 본 결과다. 설계 판단에만 쓰고 시험 기대값으로 저장하지 않는다(헌법 III).

- 시작·목표 중 하나 이상이 Core margin `0.002 m`에서 `INVALID`인 사례: `DEV-NARROW-complex`(목표), `DEV-FLOOR-complex`·`DEV-FLOOR-simple`
  (시작), `DEV-SELF-simple`(시작), `DEV-COMPOUND-SELF-OBS-complex`(둘 다). 원본 정책과 margin이 달라 생기는 차이로 보이며, 재검증에서
  불일치로 기록될 것으로 예상한다.
- 시작–목표 직접 구간이 `VALID`인 사례는 `DEV-FREE-LONG-*`·`DEV-FREE-SHORT-*` 4개뿐이고, 네 장면 모두 장애물이 없다.
  그래서 "장애물 배치가 서로 다른 장면 3개 이상"(spec SC-004)은 직접 구간만으로 채울 수 없고, 장애물 장면의 수작업 경로가 필요하다(R5).
- 위 FREE 4개를 일정 관절 속도 `0.5 rad/s`·`1.0 rad/s`로 물리 기반 실행했을 때(R6 규칙, 마무리 `2.0 s`): 실행 중 최대 추종 오차
  `0.10 rad`(0.5 rad/s)·`0.20 rad`(1.0 rad/s), 마무리 뒤 최종 오차 최대 `0.0167 rad`(shoulder_lift). 최종 오차는 두 속도에서 같아
  마무리 `2.0 s` 안에 정착했고, 크기는 중력에 따른 정상상태 처짐(원본 위치 액추에이터 `kp = 2000`, 중력 보상 없음)과 맞다.

## R5. 검증용 경로의 출처, 독립 근거, 승인

- **Decision**: 경로는 출처 종류 세 가지로 관리한다.

  | 출처 종류 | 용도 | 만드는 방법 | 독립 근거 |
  | --- | --- | --- | --- |
  | `benchmark_direct` | 정상 재생 | 재검증 `MATCH`이고 직접 구간이 유효한 DEV 사례의 `q_start → q_goal`(waypoint 2개) | 사용자 승인 |
  | `benchmark_direct` | 기대 충돌 | 재검증 `MATCH`인 `EDGE-HIT-*` 사례의 `q_start → q_goal` | 원본 기대 결과 `rejected_collision` |
  | `hand_authored` | 정상 재생 | 장애물 장면에서 사람이 경유 waypoint를 넣어 장애물을 피해 가게 작성 | 사용자 승인 |
  | `test_fixture` | 오류·제어·물리 접촉 시험 | 시험 전용 장면과 경로. 해석적으로 결과가 정해지게 만든다(예: 목표 TCP 위치를 덮는 상자) | 해석적 구성 |
  | `user_provided` | 사용자가 직접 지정한 장면·경로 실행(spec FR-031) | 사용자가 작성 | 이 기능의 시험 기대값으로 쓰지 않는다. `basis`는 사용자가 적은 값을 기록만 하고, 판정과 합격 여부는 실행 결과로 기록한다 |

  - 정상 재생 경로는 장애물 배치가 서로 다른 장면 3개 이상에서 확보한다(spec FR-012, SC-004). 후보는 장애물 없는 FREE 장면
    직접 구간 1개 이상과, `DEV-OBS-BOX-simple`·`DEV-OBS-CYL-simple`·`DEV-OBS-MULTI-simple` 중 둘 이상의 수작업 경로다.
    수작업 경로는 재검증 `MATCH`(시작·목표 유효)인 사례에서만 만든다.
  - 장애물 배치 비교(spec SC-004): 장면마다 장애물을 `(shape, size, position, orientation)` 묶음으로 만든다. `orientation`은 `w ≥ 0`이 되게
    부호를 맞춘다(`q`와 `−q`는 같은 자세). 묶음을 사전순으로 정렬한 목록이 다르면 서로 다른 배치다. 장애물 이름은 비교하지 않고, 값은 변환한
    장면 파일 값 그대로 비교한다(반올림 없음). 장애물이 없는 장면은 모두 빈 목록 하나, 즉 같은 배치로 센다.
  - 정상 재생 경로의 "유효"는 기구학적 재생과 같은 정책으로 확인하므로, 독립 근거는 사용자 승인이다(spec Assumptions).
    경로 파일의 `approval` 항목(승인자, 승인일, 범위, 확인한 재검증 기록)이 비어 있으면 합격 시험에 쓰지 않는다.
  - 승인이 Core 판정을 그대로 옮긴 것이 되지 않도록, 승인 자료에는 Core 판정과 따로 사람이 확인할 수 있는 근거를 함께 보인다:
    경로 ID, 장면의 장애물 목록(위치·크기), waypoint와 그 waypoint에서의 TCP 위치, 기구학 재검증 판정과 기록 폴더를 보인다.
    승인 자료에는 고정 쌍 두 개를 제외한 기준 거리와 그 형상 쌍, 제외 쌍을 포함한 경로 전체 최소 거리와 그 형상 쌍,
    R13 `min_clearance_m` 충족 여부를 함께 기록한다(2026-12-14 사용자 승인). 기준에 못 미치는 경로는 승인 후보에서 뺀다.
  - 승인된 정상 경로의 기구학 `VALID` 시험은 **일관성·회귀 확인**이다. 기구학적 재생이 맞게 동작한다는 증거는 해석적 fixture 시험과
    Benchmark 원본 기대 결과(기대 충돌) 시험이 따로 제공한다(R14). 물리 기반 실행의 합격 시험은 시험 전에 확정한 기준(spec FR-019)으로
    판정하므로 Core 출력을 기대값으로 쓰지 않는다.
  - 수작업 경로 작성은 자동 경로 탐색이 아니다. 사람이(구현 중에는 에이전트가 제안하고 사용자가 승인) 경유점을 정하고 Core로
    재검증만 한다(`docs/project-overview.md §범위와 비범위`).
- **Rationale**: 기대 충돌 경로는 원본 기대 결과가 독립 근거가 되고, 정상 재생 경로는 원본에 기대 결과가 없으므로 사용자 승인으로
  근거를 만든다(spec Clarifications). 시험 전용 fixture는 1단계처럼 해석적으로 결과가 정해지게 만든다(001 R13).
- **Alternatives considered**: FREE 장면 4개를 서로 다른 장면으로 계산 — 장애물 배치가 모두 "없음"으로 같아 SC-004의 의도와 맞지 않는다. 기각.

## R6. 시간 정보가 없는 경로의 시간표 규칙

- **Decision**: 규칙 `constant_joint_speed` 하나를 둔다. 구간 `i`(waypoint `i → i+1`)의 길이는
  `Δt_i = max(max_j |q_{i+1,j} − q_{i,j}| / max_joint_speed, min_segment_s)`이고 `t_0 = 0`, `t_{i+1} = t_i + Δt_i`다.
  구간 안의 참조는 관절 공간 선형 보간 `q(t) = q_i + ((t − t_i) / Δt_i)(q_{i+1} − q_i)`다. 시간 정보가 있는 경로도 같은 보간을 쓴다.
  waypoint 사이 속도는 구간마다 일정하며, 가감속 성형·시간 최적화는 하지 않는다(`docs/project-overview.md §범위와 비범위`).
- **Rationale**: 보간 방식이 1단계 구간 검사(001 R6, `joint_linear`)와 같아, 기구학적 재생이 검사한 기하 경로와 물리 기반 실행의 참조
  경로가 같은 곡선이 된다. 같은 장면·경로로 두 모드를 비교하는 spec FR-011의 전제를 만족한다.
- **Alternatives considered**: 사다리꼴 속도 성형 — 추종 오차는 줄지만 시간 최적화에 가까워지고 보간 곡선이 구간 검사와 같다는 점은
  그대로라 얻는 것이 작다. 3차 spline — 기하 경로가 직선 보간에서 벗어나 기구학적 재생과 다른 곡선을 실행한다. 둘 다 기각.

## R7. 참조 갱신과 기록 시점

- **Decision**: 물리 기반 실행은 매 물리 step마다 목표 관절각을 갱신한다(목표 갱신 주기 = 원본 timestep `0.002 s`). k번째 step 직전에
  `ref(k · timestep)`를 액추에이터 목표로 주고 step하며, step 뒤 실제 상태를 같은 시각 `k · timestep`의 참조와 비교한다.
  `t > t_end`이면 참조는 마지막 waypoint다. 기록은 `record_every_steps`마다(마지막 step은 항상) 남긴다.
- **Rationale**: 참조와 실제를 같은 시뮬레이션 시각에서 비교해야 추종 오차가 시간 지연을 섞지 않는다. 기록 간격은 파일 크기만 바꾸고
  판정은 매 step 값으로 한다.
- **Alternatives considered**: 목표를 waypoint에서만 바꾸기 — 시간화된 참조를 쓰지 않아 spec FR-016과 어긋난다. 기각.

## R8. 기구학적 재생의 표본과 판정

- **Decision**: 구간마다 001 `collision-policy/1` §관절 구간 판정의 표본 규칙(`max_joint_step`, 양 끝점 포함, `max_samples`)으로 표본을
  만든다. 앞 구간의 끝 표본과 다음 구간의 시작 표본은 같은 상태이므로 한 번만 검사한다. 표본마다 관절 상태를 직접 적용하고
  (`Simulation.set_joint_state`, 시뮬레이션 시간 불변) TCP Pose와 단일 상태 판정을 기록한다. 첫 무효 표본에서 멈추지 않고 경로 끝까지
  검사해 무효 표본 전부를 남긴다. 구간 판정은 그 구간 표본 판정의 합(하나라도 `INVALID`면 `INVALID`, `INCOMPLETE`가 있고 `INVALID`가
  없으면 `INCOMPLETE`)이고, 경로 판정도 같은 규칙으로 구간 판정을 합친다. 구간 표본 수가 `max_samples`를 넘으면 그 구간은 검사하지
  않고 `INCOMPLETE`(`SAMPLE_LIMIT_EXCEEDED`)다. 표본마다 경로 시간 `t = t_i + s · Δt_i`를 함께 기록한다.
- **Rationale**: 표본 규칙을 1단계와 같게 두면 경로 판정의 유효 범위가 `docs/requirements.md CON-003`과 001 계약 그대로 설명된다.
  1단계 `check_interval`은 첫 무효에서 멈추므로, 무효 표본 전부를 남기라는 spec FR-015 때문에 표본별 단일 상태 판정을 직접 반복한다.
- **Alternatives considered**: `check_interval`을 구간마다 호출 — 첫 무효 뒤 표본을 검사하지 않아 FR-015를 만족하지 못한다. 기각.

## R9. 물리 기반 실행의 판정과 중단

- **Decision**:
  - 시작: 첫 waypoint를 속도 0으로 직접 적용하고 액추에이터 목표도 첫 waypoint로 둔다(spec FR-021). 첫 waypoint가 단일 상태 판정에서
    `VALID`가 아니면 실행하지 않고 `INVALID_START_STATE` 오류다(spec Edge Cases).
  - 진행: `t_end + settle_s`까지 step한다(spec FR-020). 마지막 목표는 마무리 동안 그대로 유지한다.
  - 접촉: 매 step 뒤 `Simulation.contacts()`의 접촉 중 범주가 허용 접촉이 아닌 것(`self`·`base`·`floor`·`obstacle`)이 하나라도 있으면
    그 접촉 형상쌍과 시뮬레이션 시간을 기록하고 중단한다(`FORBIDDEN_CONTACT`, spec FR-018, Clarifications).
  - 수치 오류: 실제 관절 상태에 비유한 값이 생기면 중단한다(`NUMERICAL_ERROR`).
  - 합격: 완료 + 금지 접촉 0건 + 최종 도달 오차 `max_j |q_final,j − q_last_waypoint,j| ≤ final_reach_tolerance_rad`(spec FR-019).
  - 추종 오차 기록: 기록 시점마다 관절별 오차 `q − ref`, TCP 위치·방향 오차(`transforms.pose_error`). 요약은 관절별 최대 절대 오차,
    관절별 RMS, TCP 위치·방향 최대 오차. 판정에는 쓰지 않는다.
- **Rationale**: 원본 액추에이터는 중력 보상이 없어 정상상태 처짐이 남는다(R4). 실행 중 추종 오차는 속도에 비례해 커지므로(R4) 합격
  조건에서 빼고 기록만 하라는 사용자 결정과 맞다.
- **Alternatives considered**: 접촉 범주 대신 MuJoCo 접촉 쌍 전부를 금지 — 바닥과 베이스 원통 등 허용 접촉까지 실패가 된다. 기각.

## R10. 실행 제어와 수명주기

- **Decision**: 경로 실행 하나를 `PathExecution`이 맡는다. 상태는 `READY` → `RUNNING` ⇄ `PAUSED` → (`COMPLETED` | `STOPPED`)다.
  진행 단위(tick)는 기구학적 재생은 표본 1개, 물리 기반 실행은 물리 step 1개다. 동기 `advance(n)`(시험과 CLI용)과 백그라운드 `start()`
  (연속 실행) 두 방식을 같은 tick 함수로 구현하고, 일시정지·재개·중단은 tick 사이에서만 적용한다. `Simulation`은 경로 실행 동안
  `PAUSED` 상태로 두고 실행기가 lock 안에서 `step(1)`·`set_joint_state`를 호출한다(001 R7 동작표와 충돌하지 않음).
  reset은 실행 중이면 먼저 `STOPPED`(사유 `RESET`)로 끝낸 뒤 `Simulation.reset()`을 호출한다. 모드는 실행을 만들 때 정하며, 실행이 없거나
  끝난 상태에서만 다른 모드의 실행을 만들 수 있다. `READY`·`RUNNING`·`PAUSED` 실행이 있는 동안 새 실행 요청은 `INVALID_STATE`다.
- **Rationale**: tick 사이에서만 제어를 적용하면 일시정지·재개가 결과를 바꾸지 않는다(spec FR-022, SC-010). 물리 계산은 단일 스레드
  결정적이라(001 R14 결정성) 같은 tick 순서면 같은 결과가 나온다.
- **Alternatives considered**: `Simulation.run()` 연속 실행 스레드 재사용 — 그 스레드는 step마다 목표를 바꾸는 훅이 없고, 표본 단위인
  기구학적 재생에는 맞지 않는다. 기각.

## R11. 재생 입력·결과 계약의 정의 위치

- **Decision**: 문서 정본은 이 기능의 [data-model.md](data-model.md) §재생 입력·§재생 결과, 코드 정본은 `core/motionlab_core/contracts.py`
  한 곳이다(1단계와 같은 방식, 001 R10). 경로 파일 형식은 [contracts/path-format.md](contracts/path-format.md), 실행 설정·기록은
  [contracts/replay-config-and-records.md](contracts/replay-config-and-records.md)에 둔다. 1단계 형식은 바꾸지 않고 타입을 더한다.
- **Rationale**: `docs/architecture.md §위험과 미결정` 재생 입력과 결과 계약을 이 기능이 확정해 3단계에 넘긴다. 정의를 한 곳에 두면
  Windows 연동이 같은 의미를 쓴다(헌법 V).

## R12. 실행 기록

- **Decision**: 1단계 기록 폴더 구조(`<output_dir>/<RunId>/`, `run.log`, `config.yaml`, `summary.csv`, 마지막에 summary 쓰기)를 그대로 쓰고,
  경로 실행용 열과 파일을 더한다. 기구학적 재생은 `samples.csv`(표본별), 물리 기반 실행은 `timeseries.csv`(기록 시점별)와
  `contacts.csv`(금지 접촉)를 쓴다. 경로 파일 사본(`path.yaml`)과 시간표(`timetable.csv`)를 항상 남긴다. CLI는
  `python -m motionlab_core.replay_run --config <replay.yaml>`이고 종료 코드는 1단계와 같다(0 성공, 1 실행 실패, 2 설정·입력 오류).
  `summary.csv`의 `status`는 `completed` · `failed` · `interrupted` · `stopped`이고, 판정 열은 따로 둔다.
- **Rationale**: 1단계 기록 방식을 쓰라는 착수 문서와 `docs/requirements.md NFR-002`. 판정(유효·합격)과 실행 상태(완료·중단)를 다른 열로
  두어 "완료됐지만 불합격"을 구분한다.

## R13. 정량 값 (확정 — 2026-12-14 사용자 승인)

`docs/requirements.md §미결정` 정량 수용 기준 중 이 기능 몫이다. 아래 값은 계획 단계의 제안대로 **2026-12-14 사용자가 승인해 확정**했다
(수정 없음, tasks T004). 구현에서 `configs/validation/tolerances.yaml`과 `configs/replay/*.yaml`에 둔다(T005). 시험이 실패한 뒤 허용차를
넓히려면 사용자 승인과 근거 기록이 필요하다(헌법 III). 1단계 확정 값(001 R14)은 바꾸지 않는다.

| 항목 | 제안 값 | 근거 |
| --- | --- | --- |
| 최종 도달 허용차 `final_reach_tolerance_rad` | `0.03 rad`(관절별 최대 절대값) | R4 실측 최대 `0.0167 rad`의 약 1.8배. 중력 처짐이 자세에 따라 커질 여지를 둠 |
| 마무리 구간 `settle_s` | `2.0 s` | R4에서 `2.0 s` 뒤 최종 오차가 속도와 무관하게 같음(정착) |
| 기본 관절 속도 `max_joint_speed_rad_s` | `0.5 rad/s` | R4에서 실행 중 최대 추종 오차 `0.10 rad`. 시간표 규칙의 기본값이며 경로 시간 정보가 있으면 쓰지 않음 |
| 구간 최소 시간 `min_segment_s` | `0.1 s` | 같은 waypoint가 이어진 정지 구간에도 시간이 엄격히 증가하게 함 |
| 기록 간격 `record_every_steps` | `10`(`0.02 s`) | 판정은 매 step 값으로 하고 기록 크기만 줄임 |
| 정상 경로 최소 여유 `min_clearance_m` | `0.02 m`(아래 두 고정 쌍을 제외한 `self`·`base`·`floor`·`obstacle`의 모든 판정 대상 쌍과 경로 표본의 최솟값) | 정책 margin `0.002 m`의 10배. 적용 범위는 2026-12-14 사용자 승인(R5) |
| 시험 반복 수 | 사례당 1회, 결정성·일시정지 동치 시험만 2회 | 단일 스레드 결정적 계산(001 R14와 같은 근거) |
| 결정성·일시정지 동치 | 완전 일치 | 같은 tick 순서의 결정적 계산 |
| 충돌 정책 | 1단계 `configs/collision/default.yaml` 그대로 | `docs/decisions.md DEC-004` |

2026-12-14 사용자 승인에 따라 다음 두 쌍만 `min_clearance_m` 기준에서 제외한다.

| 고정 형상 쌍 | 고정 거리 | 근거 |
| --- | ---: | --- |
| `floor` / `shoulder_link/0` | 3.000 mm | 001 R14 및 원본 모델 치수 `0.163 - 0.04 - 0.06 - 0.06 = 0.003 m` |
| `pose_base_proxy` / `upper_arm_link/0` | 3.899 mm | 001 R14 및 고정 시드 관절 표본 측정 |

두 쌍의 실행 판정에는 `collision-policy/1`(margin `0.002 m`)을 적용한다. 승인 자료의 경로 전체 최소 거리에는 두 쌍을 포함한다.
예외 목록의 실행 정의는 `benchmark/motionlab_benchmark/clearance.py`에 있다.

## R14. 독립 기준값

- **Decision**: 이 기능의 시험 기대값 출처는 다음뿐이다. (1) Benchmark 원본 기대 결과(R3), (2) 해석적으로 결과가 정해지는 fixture
  장면·경로(R5 `test_fixture`), (3) 사용자 승인 기록(정상 재생 경로 — 이 출처의 기구학 시험은 일관성·회귀 확인이며 재생 정확성의
  증거는 (1)·(2)가 맡는다, R5), (4) 1단계에서 독립 기준으로 검증한 계산(기구학·충돌 판정 자체를
  다시 검증하지 않음). Core 출력을 파일로 저장해 기대값으로 쓰지 않는다(헌법 III). 시간표 규칙은 해석식(R6)으로 기대값을 계산한다.
- **Rationale**: 001 R13과 같은 원칙. 재생 기능은 1단계 계산을 조합하므로, 조합 규칙(표본, 시간, 판정 합치기, 중단)을 해석적 fixture로
  검증한다.

## R15. 코드 배치와 의존 방향

- **Decision**: 경로 실행(경로 검증, 시간표, 두 모드, 실행 제어, 기록)은 `core/motionlab_core/`에 둔다. Benchmark 판독·변환·재검증은
  새 패키지 `benchmark/motionlab_benchmark/`에 두고, 변환 결과와 추적 기록은 `benchmark/e01_v6/`에 커밋한다. 의존 방향은
  `benchmark → core`만 허용하며 `core`는 `benchmark`를 import하지 않는다(`docs/requirements.md FR-001`, 헌법 IV). 원본 저장소가 없는
  환경에서는 원본 판독 시험만 사유와 함께 건너뛰고, 커밋한 변환 결과로 하는 재검증·재생 시험은 항상 실행한다.
- **Rationale**: `docs/architecture.md §외부 의존성과 저장소 구조`가 `benchmark/`를 Benchmark 책임의 상위 위치로 정했다. 원본은 다른
  저장소에 있으므로 변환 결과를 커밋해야 시험이 이 저장소만으로 재현된다.
- **Alternatives considered**: Benchmark 코드를 `core/` 안에 — Core가 Benchmark 없이 동작해야 한다는 FR-001과 책임 분리에 어긋난다. 기각.
