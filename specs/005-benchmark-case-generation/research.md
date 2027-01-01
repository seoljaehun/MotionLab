# Research: Benchmark 제작 및 실행 통합

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Date**: 2026-12-21

각 항목은 Decision / Rationale / Alternatives 순서로 쓴다. 착수 문서가 "착수 중 결정해도 됨"으로 넘긴 항목(카탈로그 형식·경로·서비스 전달
항목, 임시 도구 위치, seed 초기화, 검증 증거 형식)은 여기서 정한다. 사용자가 정한 수용 기준은 R14에 둔다.

## R1. 착수 시점 기준선

- **Decision**: 착수 기준은 `main`의 `8ea57c94d`(docflow 5단계 반영·헌법 v1.2.0)에서 갈라진 `005-benchmark-case-generation`이다.
  공식 설정은 `configs/collision/default.yaml`(margin 0.002 m, `max_joint_step_rad` 0.005, `max_samples` 10000),
  `configs/validation/tolerances.yaml`(`replay` 절), `configs/service/default.yaml`이다. 구현 첫 task에서 전체 Ubuntu 시험을 실행해
  기준 결과(통과 수, skip 목록)를 기록한다.
- **Rationale**: E01 교체 뒤 회귀를 "같은 환경의 변경 전 실행"과 대조하려면(spec SC-007) 착수 시점 결과가 있어야 한다.
- **Alternatives**: 4단계 완료 보고의 통과 수(1,461개)를 그대로 쓰기 — 그 뒤 커밋이 있어 같은 기준이라고 확인할 수 없어 기각.

## R2. 오프라인 탐색 환경 (OMPL 2.0.2)

- **Decision**: 탐색 도구는 Ubuntu `motionlab` conda 환경(Python 3.14.8, MuJoCo 3.17.0, NumPy 2.4.6, conda-forge `ompl` 2.0.2)에서
  CPU/headless로 실행한다. 2026-12-21 확인 결과:
  - `from ompl import base, geometric, util` import 성공. `geometric.RRTConnect`, `geometric.PRM` 존재.
  - 바인딩은 nanobind다. `SpaceInformation.setStateValidityChecker`는 Python callable을 받고, `base.MotionValidator`를 Python에서
    상속해 `checkMotion`을 구현할 수 있다. 상태는 `space.allocState()`로 만든다(`base.State`는 직접 생성 불가).
  - 2D 막힌 상자 시험에서 RRT-Connect(seed 101)·PRM(seed 404) 모두 정확해(`Exact solution`, `hasExactSolution() = True`), 경로
    양 끝이 시작·목표와 같음. 콜백 호출 확인(상태 853회, motion 8361회).
  - `util.RNG.setSeed`는 프로세스에서 RNG를 처음 쓰기 전에만 유효하다(이후 호출은 "Random number generation already started" 오류
    출력, 결정성 보장 안 됨).
  - 프로세스 종료 때 nanobind leak 경고가 출력되지만 종료 코드는 0이다.
- **Rationale**: 시도마다 seed를 확실히 적용하고, 바인딩의 참조 수명 문제가 공식 검증에 섞이지 않도록 **탐색 시도 하나 = 새 Python
  프로세스 하나**로 실행한다(R5). leak 경고는 시도 프로세스의 stderr로 기록만 하고 판정에 쓰지 않는다.
- **Alternatives**: 한 프로세스에서 여러 시도 — seed가 첫 시도에만 적용돼 기각. 패키지 버전 변경 — 사용자 담당이고 현재 필요 없음.

## R3. 패키지 배치와 의존 경계

- **Decision**:
  - 오프라인 제작 도구: 새 패키지 `benchmark/motionlab_casegen/`. OMPL을 import하는 곳은 이 패키지의 `planning` 모듈 하나뿐이다.
    Core(`motionlab_core`)의 공개 API만 쓴다.
  - 공식 자산 읽기·검증: Core 쪽 새 모듈 `core/motionlab_core/benchmark_catalog.py`. 파일만 읽고 `motionlab_casegen`·`ompl`을 import하지
    않는다(기존 R5 원칙: 서비스는 Benchmark 자산을 파일로만 읽음).
  - 의존 방향 시험(`tests/unit/test_dependency_direction.py`)을 넓혀 `core/`, `core/motionlab_protocol/`, `visualization/`이
    `ompl`·`motionlab_casegen`을 import하지 않음을 `ast`로 확인하고, `ompl`을 막은 하위 프로세스에서 서비스 시작과 공식 사례 로드·
    기구학 재생이 되는지 확인한다(spec FR-011, SC-009).
- **Rationale**: `docs/requirements.md CON-006`과 헌법 IX의 분리를 정적·동적 두 방법으로 확인한다.
- **Alternatives**: 기존 `motionlab_benchmark`에 넣기 — 그 패키지는 E01 과거 증거로 비활성 처리하므로(spec Clarifications) 섞지 않음.

## R4. 직접 연결 판정과 유형 의도

- **Decision**: 직접 연결은 `[start_q, reference_goal_q]` 두 waypoint 경로를 Core 구간 검사(공식 정책)로 판정한다. 결과를
  `VALID` · `BLOCKED` · `INCOMPLETE` · `ERROR`로 기록하고, `BLOCKED`면 위반 형상쌍의 범주(self · base · floor · obstacle)와 첫 위반
  위치(보간 비율 t, 관절 상태)를 남긴다. 유형별 의도는 data-model §BenchmarkType의 `expected_direct`·`intended_violation`으로
  정한다. Core 구간 검사는 첫 위반에서 멈추므로, `BLOCKED`이면 R6 조밀 표본으로 직접 연결 전 구간을 다시 판정해 위반 범주 집합을
  구한다. 집합이 의도 범주 하나뿐이면 의도한 위반이다. 의도 범주가 없거나 다른 범주가 섞이면 `INTENT_MISMATCH`로 보고하고(섞인
  경우 범주 목록과 각 첫 위반 위치 기록) 탐색하지 않는다. 대표 사례가 의도한 위반을 섞임 없이 보이게 하기 위해서다.
- **Rationale**: spec FR-007의 분기를 기계적으로 판정하려면 위반 범주와 의도를 같은 어휘로 비교해야 한다.
- **Alternatives**: 위반 형상쌍 이름으로 비교 — 장면마다 이름이 달라 범주로 비교.

## R5. 탐색 절차와 seed

- **Decision**:
  - 순서: RRT-Connect seed 101 → 202 → 303(각 30 s) → 앞에서 검증된 정확해가 없을 때 PRM seed 404 → 505(각 120 s). 사례당 탐색
    상한 330 s(spec FR-009). 첫 검증 통과 해에서 멈춘다.
  - 시도마다 새 프로세스: 시작 직후 `RNG.setSeed(seed)` → 공간·검사기·planner 생성 → `solve(time_limit)` → 정확해이면 waypoint를
    float64 그대로 JSON으로 출력 → 종료. 부모 프로세스가 시간 상한 + 30 s 여유로 감시하고 넘으면 종료시켜 `TIMEOUT`으로 기록한다.
  - 예산: 330 s는 planner `solve` 시간 한계의 합(30 s × 3 + 120 s × 2)이다. 하위 프로세스 시작·Core 로드·종료 시간은 예산에 넣지
    않고 시도별 벽시계 시간으로 따로 기록한다.
  - 비정상 종료: 시도 프로세스가 0이 아닌 종료 코드나 신호(메모리 부족 종료 포함)로 끝나거나 출력이 없거나 읽을 수 없으면 `ERROR`로
    분류하고 종료 코드·신호·stderr를 남긴 뒤 다음 시도로 넘어간다. `ERROR` 시도는 검토 보고에 표시한다.
  - 상태 공간: 6차원 `RealVectorStateSpace`, 경계는 `motionlab_core`가 원본 MJCF에서 읽은 관절 한계.
  - 상태 판정: Core의 단일 상태 충돌 검사(공식 정책)에서 `VALID`이고 최소 거리(고정 쌍 2개 제외)가 0.02 m 이상일 때만 참(R14-1).
  - edge 판정: `MotionValidator.checkMotion`이 Core 구간 검사(공식 정책, 같은 `max_joint_step_rad`)를 부른다. OMPL의 상대 해상도
    (`setStateValidityCheckingResolution`)는 쓰지 않고, 모든 edge를 Core 구간 검사로 판정한다. 두 끝점 포함은 Core 구간 검사
    계약을 따른다. Core 구간 검사 결과는 판정만 주므로, 여유는 같은 edge를 `max_joint_step_rad` 간격으로 나눈 표본에서 Core 단일 상태
    검사의 최소 거리(고정 쌍 2개 제외)로 따로 재고 0.02 m 이상을 요구한다(R14-1).
  - 결과 분류: `EXACT`, `APPROXIMATE`(거부), `NO_SOLUTION`, `TIMEOUT`, `ERROR`. 정확해라도 시작·끝 waypoint가 입력과 비트 단위로
    다르면 거부한다.
  - 단순 정리: 정확해를 얻으면 waypoint 사이 직접 연결을 앞에서부터 시도하는 결정적 shortcut(중간 waypoint 제거만, 새 점 추가
    없음)을 한 번 적용한다. 정리 결과는 Core 구간 검사와 의도 확인을 다시 통과할 때만 쓰고, 정리 전 경로를 함께 저장한다. 정리 결과가 검증(조밀 검증·최소
    여유 포함)을 통과하지 못하면 정리 전 경로를 참조 후보로 쓰고 실패 내용을 기록한다.
- **Rationale**: seed 값은 착수 문서 예시를 그대로 확정한다. OMPL 내부 정리(`simplifySolution`)는 난수를 쓰므로 쓰지 않는다.
- **Alternatives**: OMPL `PathSimplifier` — 난수·보간 추가로 재현·검증 범위가 커져 기각.

## R6. 독립 추가 조밀 검증

- **Decision**: 새 모듈 `motionlab_casegen.dense`가 각 구간을 `h = max_joint_step_rad / 2`(현행 0.0025 rad)로
  `N = max(1, ceil(max|q_next − q_prev| / h))` 등분하고 양 끝점 포함 N+1개 표본을 Core의 **단일 상태** 충돌 검사로 판정한다.
  보간과 분할은 Core 구간 검사 코드를 쓰지 않고 이 모듈에서 따로 구현한다. 위반 0, 미완료 0, 오류 0일 때만 통과다.
- **Rationale**: 헌법 IX가 요구하는 "Core 구간 검사와 그와 독립된 추가 조밀 검증"이다. 단일 상태 판정은 Core를 쓰지만, 표본 생성·
  간격·집계가 독립이고 간격이 절반이므로 구간 검사 표본 사이의 위반을 잡을 수 있다. 표본 기반 유효성의 한계는
  `docs/requirements.md CON-003`대로 기록한다.
- **Alternatives**: 연속 충돌 검사 — 범위 밖(`docs/project-overview.md §범위와 비범위`).

## R7. 참조 시간표

- **Decision**: 기존 규칙 `constant_joint_speed`(`configs/validation/tolerances.yaml`의 `replay.max_joint_speed_rad_s` 0.5,
  `min_segment_s` 0.1)를 Core의 기존 시간표 함수로 적용해 `times`를 계산하고, 참조 경로 파일에 `times`로 저장한다. 사례 기록에
  규칙 이름·값·총시간을 남긴다.
- **Rationale**: "단순하고 보수적인 규칙"(spec FR-015)이며, 이미 2·3단계에서 두 실행 모드로 검증한 규칙이다. `times`를 파일에 두면
  서비스 설정의 기본 시간표가 바뀌어도 공식 사례의 시간이 바뀌지 않는다.
- **Alternatives**: 서비스 설정의 규칙에 맡기기(`times` 생략) — 설정 변경이 공식 자산을 바꿔 재현성(B09)을 해쳐 기각.

## R8. 물리 기반 실행 판정

- **Decision**: 참조 경로(`purpose: normal`)를 기존 물리 기반 실행으로 실행하고, 기존 합격 규칙(`specs/002-benchmark-path-execution/
  data-model.md` §PhysicsExecutionResult: `COMPLETED` ∧ 금지 접촉 0 ∧ 최종 관절 오차 ≤ `final_reach_tolerance_rad` 0.03 rad)으로
  `PASS`/`FAIL`을 정한다. 추종 오차 요약은 기록만 한다. 검토 요청 전에 모든 후보의 결과를 확정한다(spec Clarifications).
- **Rationale**: 기존 수용 기준을 그대로 쓴다(헌법 III, spec FR-016).
- **Alternatives**: 이 기능 전용 물리 기준 — 기존 기준과 다른 합격을 만들어 기각.

## R9. 공식 자산 배치와 형식

- **Decision**: 모두 YAML(UTF-8, 기존 `yaml_io` 규칙: 중복 키 거부)로 둔다.

  ```text
  benchmark/
  ├── catalog.yaml                  # 공식 카탈로그(승인 사례만)
  ├── review.yaml                   # 검토 목록(승인 대기 후보)
  ├── types.yaml                    # 10개 유형 정의(의도·기대 직접 판정)
  ├── README.md                     # 사용 안내
  ├── scenes/<scene-name>.yaml      # 기존 장면 형식 그대로
  ├── cases/<type-id>/<case-id>/
  │   ├── reference.yaml            # 참조 경로(기존 경로 형식, times 포함)
  │   ├── direct.yaml               # 직접 연결 경로(기존 경로 형식)
  │   ├── validation.yaml           # 검증 기록(정리 전 경로는 search.raw_waypoints)
  │   └── approval.yaml             # 승인 기록(사용자 결정 후)
  └── validation/<type-id>-review.md # 유형별 검토 보고
  ```

  임시 후보·시도 원시 출력은 Git 미추적 `experiment/benchmark-generation/<type-id>/<case-id>/`에 두고, 공식 사례로 채택한 경로의
  탐색 기록(시도 목록과 정리 전 경로)은 `validation.yaml`의 `search`로 옮긴다. 같은 후보를 다시 탐색하면 작업 폴더의 이전 기록을
  덮어쓴다(2026-12-31 사용자 결정으로 실제 방식에 맞춤, tasks T069).
- **Rationale**: 착수 문서 §8의 논리 구성을 따르고, 기존 장면·경로 로더를 그대로 쓴다. 경로와 시간표는 같은 파일(`times`)에 둔다.
- **Alternatives**: 사례별 `case.yaml` — 카탈로그와 중복돼 단일 정본이 깨져 기각.

## R10. 경로 출처 표기 확장

- **Decision**: 기존 `ProvenanceKind`에 `benchmark_generated`를 더한다(경로 형식 계약 확장, 하위 호환). 참조·직접 경로의
  `provenance`는 `kind: benchmark_generated`, `source_case: <type-id>/<case-id>`, `trace_ref: benchmark/cases/<type-id>/<case-id>/
  validation.yaml`, `basis: user_approval`(참조) 또는 `analytic`(직접 연결: 두 끝점의 선형 보간)이다. 승인 뒤 참조 경로에 기존
  `approval` 필드(`revalidation_ref`는 `validation.yaml`, `min_distance_m`은 최종 검증 최소 거리)를 채운다.
  `trace_ref`의 사례 ID 일치 검사는 기존 규칙(`#<case>` 또는 경로 안 사례 ID)을 새 형식에 맞게 넓힌다.
- **Rationale**: 탐색으로 만든 경로를 `hand_authored`나 `benchmark_direct`로 적으면 출처가 거짓이 된다(`docs/requirements.md FR-006`).
- **Alternatives**: 새 필드 추가 — 경로 최상위 키 제한을 바꿔야 해 범위가 큼.

## R11. 카탈로그 로드와 Pose 기반 입력 분리

- **Decision**: `benchmark_catalog.py`가 `catalog.yaml`과(설정 시) `review.yaml`을 읽어 검증한 뒤 `BenchmarkCatalog`를 만든다.
  - 검증: 유형 ID가 `types.yaml`의 10개 중 하나, `(type_id, case_id)` 유일, `case_id`가 유형 안에서 유일, 참조 파일 존재와 SHA-256
    일치, 장면 파일의 `scene_id` 일치, 모델 ID·정책 해시·허용차 해시가 현재 값과 일치, 공식 카탈로그 항목은 `approval_status`가
    `approved`(또는 `approved_kinematic_only`)이고 `approval.yaml`이 있음. 실패한 항목은 목록에 `error`와 함께 남긴다(기존 카탈로그
    방식). 카탈로그 파일 자체를 읽지 못하면 오류 항목 하나가 된다.
  - 입력 분리: `case_input(type_id, case_id)`는 `BenchmarkCaseInput`(장면 정의, `start_q`, `goal_tcp_pose`, 요청 제약)만 돌려주고,
    `case_reference(...)`가 참조 목표 q·경로·검증 기록 참조를 따로 돌려준다(spec FR-023). 입력 객체에 참조 필드가 없음을 시험한다.
- **Rationale**: 공식 사례의 선택·로드는 이 한 곳을 거친다(헌법 IX, spec FR-021–FR-023).
- **Alternatives**: 서비스 `catalog.py` 안에 직접 구현 — headless 도구·시험이 서비스 없이 쓸 수 없어 기각.

## R12. 서비스·통신·화면 연동

- **Decision**:
  - 서비스 설정의 `benchmark` 절을 `{catalog, review, show_review}`로 바꾼다(`show_review` 기본 `false`). 기존 `{cases,
    revalidation, paths}` 형식은 제거한다(E01 활성 참조 제거).
  - 사례 선택은 기존 `select_scene` 명령을 그대로 쓴다. 키는 `case/<type-id>/<case-id>`, 장면의 `initial_joint_positions`가
    `start_q`다. 공식 사례의 경로는 기존 `start(path_id, mode)`로 실행한다(path_id는 `<type-id>_<case-id>_ref`,
    `<type-id>_<case-id>_direct`, 기존 path_id 규칙에 `.`이 없어 2026-12-21 사용자 결정으로 바꿈). 새 명령은 없다.
  - 통신 프로토콜 버전을 `1` → `2`로 올린다. `welcome.catalog`에 `benchmark`(유형 목록과 사례 요약)를 더하고, `scenes`의 Benchmark
    항목에서 E01 필드(`comparison`, `reason_code`, `reason`, `uses`)를 사례 필드로 바꾼다. `scene` 메시지에 선택 사항 `case`(목표 TCP
    Pose, 참조 목표 q, 승인 상태, 제한 표시)와 `appearance`(장애물별 표시 색)를 더한다. 자세한 형식은
    [contracts/catalog-protocol.md](contracts/catalog-protocol.md).
  - Viewer: 장면 영역에 유형 선택 → 사례 목록(승인 대기 표시, 물리 제한 표시) → [적용]을 둔다. 기존 [시작 자세 보기]·[목표 자세
    보기]는 `start_q`·`reference_goal_q`를 쓴다. 3차원 화면에 목표 TCP 마커(물리 형상 없음)를 그리고, 장애물은 `appearance` 색으로
    그린다(없으면 기존 색).
  - 늦은 메시지: 기존 계약(새 `scene` 뒤 이전 장면 `snapshot` 없음, 명령 `id` 순서)을 그대로 쓰고, 앱은 마지막으로 보낸 선택과
    다른 `scene_key`의 결과를 화면에 반영하지 않는다(spec FR-028).
- **Rationale**: 기존 명령으로 선택·로드·실행이 되므로 통신 변경은 목록과 표시 정보뿐이다(spec FR-031 최소 범위).
- **Alternatives**: `select_case` 새 명령 — 장면 선택과 같은 상태 전이를 중복 구현해 기각. 장면 파일에 색 추가 — 장면 ID와 1단계
  장면 계약이 바뀌어 기각.

## R13. E01 전환 범위

- **Decision**: 2026-12-21 저장소 조사 결과를 다음 세 갈래로 처리한다(spec FR-034). 최종 목록은
  `specs/005-benchmark-case-generation/validation/e01-inventory.md`에 둔다.

  | 갈래 | 대상 | 처리 |
  | --- | --- | --- |
  | 활성 실행 참조(교체) | `configs/service/default.yaml`의 `benchmark` 절, `core/motionlab_core/service/catalog.py`의 E01 사례 읽기(`_benchmark_entries`, `_revalidation`), Viewer의 E01 필드 표시(`presenter.py` 비교 상태·사유·용도), 공식 경로를 입력으로 쓰는 시험(`tests/integration/test_replay_benchmark_paths.py`, `test_replay_benchmark_collision.py`, `test_replay_physics.py`·`test_replay_records.py`의 E01 경로 사용 부분, `tests/windows/win_execution.py`), 이전 `benchmark` 설정 키를 쓰는 서비스 시험(`tests/unit/test_service_config.py`, `test_service_catalog.py`), 프로토콜 1을 고정한 Viewer 시험(`tests/unit/test_viewer_connection.py`), 경로 형식 시험 자료 `tests/fixtures/paths/invalid_trace_ref_missing.yaml`·`invalid_trace_ref_case_mismatch.yaml`(2026-12-22 사용자 결정으로 활성 분류), 경로 형식 계약 예시의 Benchmark 위치 | 새 공식 자산 또는 `tests/fixtures/` 독립 최소 입력으로 바꾸고 검증 의도·기준 유지 |
  | E01 변환 자산·전용 도구(제거) | `benchmark/e01_v6/`, `benchmark/motionlab_benchmark/`, 전용 시험(`tests/unit/test_benchmark_clearance.py`, `test_benchmark_convert.py`, `test_benchmark_source.py`, `test_e01_active_refs.py`, `tests/integration/test_benchmark_artifacts.py`, `test_benchmark_revalidate.py`, `test_benchmark_source_real.py`)과 시험 입력(`tests/_benchmark_fixture.py`, `tests/fixtures/benchmark/`) | 활성 참조 0건을 확인한 뒤 제거. 복원 커밋은 `docs/decisions.md DEC-006`. Core를 독립 기준값으로 확인하는 시험(`test_benchmark_clearance.py`의 고정 형상쌍 거리)은 다른 시험 파일로 옮겨 유지 |
  | 이전 단계 기록(보존) | 1~4단계 `specs/`·`kickoff/`, Git 이력 | 내용 변경 없음. 제거한 파일을 가리키는 링크가 끊어지는 것은 허용 |
  | 측정 도구(입력 교체) | `tests/perf/`의 `common.py`, `bench.py`, `prepare.py`, `compare.py`, `README.md` | 고정 입력을 공식 사례로 바꿈. 4단계 측정값과는 입력이 달라 직접 비교하지 않으며, 4단계 측정은 복원 커밋에서 재현 |

  "활성 실행 참조"는 `configs/`, `core/`, `visualization/`, `benchmark/catalog.yaml`·`review.yaml`·`cases/`·`scenes/`,
  `benchmark/README.md`의 사용 절차, 전용 도구·측정 도구 갈래에 들지 않는 `tests/` 파일이다. 폐기 ID·경로 검사(spec FR-037)는 제거
  전에 이 범위에서 `e01_v6`, E01 사례 ID 형식(`DEV-`, `EDGE-`, `NEAR-`, `INVALID-` 접두어)을 찾는 자동 시험으로 한다. 제거 뒤에는 이 시험도 함께
  제거하고, 같은 검색을 코드·설정·시험 전체에 실행한 결과를 `validation/e01-inventory.md`에 남긴다.
- **Rationale**: 2026-12-31 clarify 결정, `docs/decisions.md DEC-006`, 헌법 II를 따른다.
- **Alternatives**: 과거 증거로 저장소에 계속 보존, Git 이력까지 제거 — 비교와 이유는 `docs/decisions.md DEC-006`.

## R14. 사용자가 정한 수용 기준 (2026-12-21)

다음 둘은 시험 전에 확정해야 하는 수용 기준이며(헌법 III), 실행 B 중 사용자가 정했다(spec Clarifications).

1. **최소 여유 거리**: 공식 참조 경로의 최종 최소 거리(기존 고정 쌍 2개 제외)가 기존 정상 후보 기준 `min_clearance_m` 0.02 m
   (`configs/validation/tolerances.yaml` `replay`, 002 research R13) 이상이어야 공식 사례가 된다. **예외는 없다.** Core 구간 검사와
   조밀 검증의 모든 표본(waypoint 포함)에서 Core 단일 상태 검사의 최소 거리로 판정한다. `narrow-passage`·`shelf`·`container`처럼 좁은 공간은 후보 설계 때 통로·칸·입구의 양옆 여유를
   0.02 m보다 크게 잡는다. 탐색 단계의 상태·edge 판정은 공식 정책의 Core 판정이 `VALID`이고 그 결과의 최소 거리(고정 쌍 2개
   제외)가 0.02 m 이상일 때만 참으로 한다(R5). Core 정책 설정은 바꾸지 않는다. 최종 검증에서 기준에 못 미치면 장면이나 끝점을 다시
   설계한다.
2. **유형별 대표 회피 사례의 범위**: 직접 연결이 의도한 위반으로 `BLOCKED`여야 하는 "대표 사례"는 `single-obstacle`, `barrier`,
   `cluttered-space`, `shelf`, `narrow-passage`, `container`, `self-collision`, `ground`에서 각 1개 이상이다. `open-space`는 모든
   사례가 직접 연결 `VALID`이고, `tabletop`은 사례별 의도에 따른다(data-model §BenchmarkType). 추천안 그대로 확정.

## R15. 시험 전략

- **Decision**:
  - 도구 시험(독립 기준): 해석적으로 판정을 아는 시험 장면(`tests/fixtures/benchmark-gen/`)에서 직접 연결·조밀 검증·탐색 결과
    분류·정확해 거부·끝점 덮어쓰기 거부·정리 전후 보존을 시험한다. 기대값은 장면 기하(상자 면까지 거리 등)에서 손으로 구한다.
  - 카탈로그 시험: 정상·경계(사례 2개 유형, 3개 유형)·오류(중복 ID, 누락 파일, 해시 불일치, 모델·정책 불일치, 미승인 항목의 공식
    카탈로그 등록, 알 수 없는 유형) 시험 카탈로그로.
  - 서비스·통신 시험: 기존 `tests/_service_fixture.py` 방식으로 선택·로드·전환·오류·늦은 메시지.
  - 공식 사례 회귀: 공식 카탈로그의 모든 사례를 다시 검증하는 시험(검증 기록과 대조). Core 정확성 시험의 기대값으로 쓰지 않는다
    (헌법 III).
  - Windows: 기존 `tests/windows/run.py`에 사례 선택·로드·실행·전환·오류 확인을 더하고, 유형별 사용자 확인 목록을 둔다.
- **Rationale**: 헌법 III·IX, spec SC-002·SC-005·SC-010.
