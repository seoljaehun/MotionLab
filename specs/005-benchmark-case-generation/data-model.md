# Data Model: Benchmark 제작 및 실행 통합

**Feature**: [spec.md](spec.md) | **Research**: [research.md](research.md)

1~3단계 자료형(장면 `SceneDefinition`, 경로 `JointPath`·`PathProvenance`, `Pose`, 충돌 결과, 실행 결과)은 다시 정의하지 않고
`specs/001-core-foundation/data-model.md`, `specs/002-benchmark-path-execution/data-model.md`,
`specs/003-windows-integration/data-model.md`를 따른다. 단위는 내부 단위(m, rad, s)다. 파일 형식은
[contracts/catalog-format.md](contracts/catalog-format.md).

## 식별자

| 이름 | 형식 | 규칙 |
| --- | --- | --- |
| `type_id` | `open-space` 등 10개 고정 값 | 아래 §BenchmarkType 표 |
| `case_id` | `[a-z0-9-]{1,40}` | 유형 안에서 유일. 공식·검토 목록을 합쳐 `(type_id, case_id)` 유일 |
| 사례 키 | `case/<type_id>/<case_id>` | 서비스 장면 키(`select_scene`의 `key`) |
| 경로 ID | `<type_id>.<case_id>.reference`, `<type_id>.<case_id>.direct` | 기존 `path_id` 규칙 |
| 장면 이름 | `<type_id>-<case_id>` (64자 이하) | 기존 장면 이름 규칙 `[a-z0-9_-]{1,64}` |
| 해시 | `sha256:<64 hex>` | 파일 바이트의 SHA-256 |

## BenchmarkType

`benchmark/types.yaml`에 고정. 공식 카탈로그는 10개 유형을 모두 가져야 완료다(spec FR-001).

| 순서 | `type_id` | `expected_direct` (대표 사례) | `intended_violation` | 비고 |
| --- | --- | --- | --- | --- |
| 1 | `open-space` | `VALID` (모든 사례) | — | 위반 없는 이동·자세 변화 |
| 2 | `single-obstacle` | `BLOCKED` | `obstacle` | 지정 장애물 1개 |
| 3 | `barrier` | `BLOCKED` | `obstacle` | 벽·칸막이 |
| 4 | `cluttered-space` | `BLOCKED` | `obstacle` | 장애물 3~5개 내외 |
| 5 | `tabletop` | 사례별(후보 설계 때 의도에서 정해 직접 연결 실행 전 고정, spec FR-006) | `obstacle` (해당 시) | 작업대·상판 물체 |
| 6 | `shelf` | `BLOCKED` | `obstacle` | 칸·층 |
| 7 | `narrow-passage` | `BLOCKED` | `obstacle` | 통로 치수·링크 여유 기록. 양옆 여유를 0.02 m보다 크게 설계 |
| 8 | `container` | `BLOCKED` | `obstacle` | 한 끝점 TCP 내부, 다른 끝점 외부 |
| 9 | `self-collision` | `BLOCKED` | `self` | 장애물 없는 기본 장면 |
| 10 | `ground` | `BLOCKED` | `floor` | 바닥 근접 |

"대표 사례"는 `open-space`·`tabletop`을 뺀 8개 유형에서 유형당 1개 이상이다(research R14-2, 2026-12-21 사용자 결정). 대표가 아닌 사례의 기대 직접 판정은 사례마다 적는다.

## BenchmarkCase (카탈로그·검토 목록 항목)

| 필드 | 타입 | 규칙 |
| --- | --- | --- |
| `type_id`, `case_id` | 문자열 | 위 식별자 규칙 |
| `display_name` | 문자열 | 화면 표시 이름(한글 가능) |
| `description`, `motion_intent` | 문자열 | 사례 설명, 관찰할 주동작 |
| `representative` | bool | 유형 대표 사례 여부 |
| `scene` | `{ref, scene_id, sha256}` | `benchmark/scenes/*.yaml`. 장면의 `initial_joint_positions` = `start_q` |
| `start_q` | float64 × 6 | 유한, 관절 한계 안, 단일 상태 `VALID` |
| `goal_tcp_pose` | `{position[3], quaternion[4] (w,x,y,z)}` | `reference_goal_q`의 공개 FK 결과(`fk` 허용차) |
| `constraints` | 표 | 요청 제약. 현재 `{}`(빈 표). Pose 기반 공통 입력의 일부 |
| `reference_goal_q` | float64 × 6 | 참조 자료(공통 입력 아님) |
| `expected_direct` | `VALID` · `BLOCKED` | 실제 판정과 같아야 함 |
| `direct` | `{ref, sha256}` | 직접 연결 경로 파일 |
| `reference` | `{ref, sha256}` | 참조 경로(시간표 포함) |
| `validation` | `{ref, sha256}` | 검증 기록 |
| `approval` | `{ref, sha256}` 또는 없음 | 공식 카탈로그는 필수, 검토 목록은 없음 |
| `approval_status` | `pending` · `approved` · `approved_kinematic_only` | 공식 카탈로그는 `approved*`만, 검토 목록은 `pending`만 |
| `appearance` | `{<장애물 이름>: <팔레트 색 이름>}` | `types.yaml`의 `palette`에 있는 이름만. 장면에 없는 장애물 이름은 오류 |
| `identity` | `{model_id, collision_policy_sha256, tolerances_sha256}` | 로드 때 현재 값과 같아야 함 |

### 상태 전이

```text
(후보 생성) → candidate ─자동 검증 통과→ review(pending) ─사용자 승인→ catalog(approved | approved_kinematic_only)
                    │                         │                   └─ 자산 변경 → review(pending)로 되돌림(재검증·재승인)
                    └─ 실패·UNRESOLVED → 기록만(공식·검토 목록에 없음)   └─ 사용자 수정·제외/교체 → candidate 또는 삭제
```

- `approved_kinematic_only`는 물리 `FAIL`인 사례를 사용자가 예외 승인한 경우뿐이며, 화면과 목록에 제한 표시를 한다(spec FR-017).
- 검토 목록에 내려면 물리 결과가 `PASS` 또는 `FAIL`로 확정돼 있어야 한다(`PENDING` 금지, spec Clarifications).

## 팔레트 (`types.yaml`의 `palette`)

| 이름 | RGBA |
| --- | --- |
| `brown` | 0.55, 0.38, 0.24, 1 |
| `beige` | 0.80, 0.72, 0.58, 1 |
| `warm-gray` | 0.58, 0.55, 0.50, 1 |
| `slate-blue` | 0.30, 0.38, 0.52, 1 |

비교 대상 색(spec FR-003): 로봇 재질 `black`·`jointgray`·`linkgray`·`urblue`(Menagerie MJCF), 참조 TCP 표식(`renderer.py`
`_REFERENCE_RGBA`), 목표 TCP 마커(새 상수, 0.85, 0.25, 0.75), 결과 성공 `#1b7f3b`·실패 `#b3261e`(`panels.py`). 2026-12-21 계산 결과
최소 거리는 팔레트–비교 대상 0.261(`beige`–`linkgray`), 팔레트끼리 0.289(`beige`–`warm-gray`)로 기준 0.25 이상이다. 시험은 이 값을
코드의 실제 상수에서 다시 계산한다.

## BenchmarkCaseInput (Pose 기반 공통 입력)

`scene`(장면 정의), `start_q`, `goal_tcp_pose`, `constraints`만 가진다. `reference_goal_q`, 경로, 검증·탐색 기록을 담지 않는다
(spec FR-023, `docs/architecture.md §구성요소 간 약속` 공식 Benchmark 입력과 참조 자산).

## BenchmarkCaseReference (검증·재생 자료)

`reference_goal_q`, `expected_direct`, 직접·참조 경로(`JointPath`), 검증 기록 참조, 승인 상태.

## CaseValidation (`validation.yaml`)

| 절 | 필드 |
| --- | --- |
| `identity` | 모델 ID, 장면 ID, 정책·허용차·경로 파일 SHA-256, 버전(Python, MuJoCo, NumPy, OMPL), 실행 명령, 시각(UTC), Git 커밋 |
| `endpoints` | `start_q`·`reference_goal_q` 유효성, FK 목표 Pose 일치(위치·방향 오차), 시작·목표 TCP 위치(mm), 위치 차이(mm), 방향 변화(°), 관절별 변화량(°) |
| `direct` | 판정(`VALID`·`BLOCKED`·`INCOMPLETE`·`ERROR`), 위반 범주·형상쌍, 첫 위반 t·관절 상태, 최소 거리, 표본 수 |
| `search` | 시도 목록(방법, seed, 시간 한계, 경과 시간, 결과 `EXACT`·`APPROXIMATE`·`NO_SOLUTION`·`TIMEOUT`·`ERROR`, waypoint 수), 채택 시도, 정리 여부와 전후 waypoint 수. 직접 연결 채택이면 빈 목록. 예산 소진이면 `UNRESOLVED` |
| `clearance` | 최종 경로 최소 거리(고정 쌍 2개 제외)와 형상쌍, 제외 쌍 포함 최소 거리와 형상쌍, 기준 0.02 m 충족 여부(미충족이면 `auto_result: FAIL`, 예외 없음) |
| `path` | waypoint 수, 최대 관절 간격(rad), 관절 경로 길이(rad, 인접 L2 합), TCP 경로 길이(m), 우회량(TCP 경로 길이 − 직선 거리) |
| `checks` | Core 구간 검사(정책·표본 수·위반·미완료·최소 거리·형상쌍), 조밀 검증(h, 표본 수, 위반·미완료·최소 거리·형상쌍), 재로딩 후 재검증 결과 |
| `timing` | 규칙 이름·값, 총시간(s) |
| `kinematic` | 기구학적 재생 결과(상태, 시작·끝 정합, 충돌 판정), 기록 폴더 |
| `physics` | 물리 기반 실행 `acceptance`(`PASS`·`FAIL`), 사유, 최종 관절 오차, 추종 요약, 금지 접촉, 기록 폴더 |
| `resources` | 단계별 경과 시간, CPU 시간, 최대 RSS |
| `auto_result` | `PASS` · `FAIL`(사유 목록) |

## CaseApproval (`approval.yaml`)

`decision`(`approved` · `approved_kinematic_only` · `revise` · `exclude` · `replace`), `decided_on`(사용자 결정 시각), `recorded_on`,
`quote`(사용자 결정 원문), `scope`, `validation_sha256`(승인 당시 검증 기록 해시), `exception`(예외 승인이면 사유와 제한 내용).
승인 뒤 `validation.yaml`이나 참조 자산 해시가 바뀌면 카탈로그 검증이 실패한다(재검증·재승인 필요).

## TypeReview (`benchmark/validation/<type_id>-review.md`)

유형별 검토 보고. spec FR-033 항목과 사용자 결정 기록 위치를 담는다.

## E01TransitionInventory (`validation/e01-inventory.md`)

참조 위치(파일·줄), 갈래(활성 실행 참조·과거 증거·측정 재현 도구), 처리 방법, 처리 결과·커밋.

## 오류

새 code는 만들지 않는다. 카탈로그 오류는 기존 code를 쓴다: 형식·필드 오류 `INVALID_CONFIG`, 장면 `INVALID_SCENE`, 경로
`INVALID_PATH`, 장면·모델·해시 불일치 `MODEL_SCENE_MISMATCH`, 없는 사례 `NOT_FOUND`(통신).
