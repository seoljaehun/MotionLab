# Contract: 공식 Benchmark 카탈로그·검토 목록 파일

필드 정의와 검증 규칙은 [data-model.md](../data-model.md)가 정본이다. 이 문서는 파일 위치·형식과 예시만 보인다.
장면·경로 파일은 기존 계약(`specs/001-core-foundation/contracts/scene-schema.md`,
`specs/002-benchmark-path-execution/contracts/path-format.md`)을 따른다.

## 파일 규칙

- UTF-8 YAML, 중복 키·알 수 없는 키·타입 불일치는 `INVALID_CONFIG`. 상대 경로는 해당 파일 기준이다.
- `benchmark/catalog.yaml`: 공식 카탈로그. `approval_status`가 `approved` · `approved_kinematic_only`인 항목만.
- `benchmark/review.yaml`: 검토 목록. `approval_status: pending` 항목만. 형식은 카탈로그와 같다.
- `benchmark/types.yaml`: 10개 유형 정의. 순서·ID 변경은 이 기능의 spec 변경이다.
- 두 목록을 합쳐 `(type_id, case_id)`가 겹치면 두 항목 모두 오류로 표시한다.
- 모든 `ref`는 카탈로그 파일 기준 상대 경로이며, 실제 경로(심볼릭 링크 해석 후)가 `benchmark/scenes/` 또는 `benchmark/cases/` 안이어야
  한다. 절대 경로, `..`로 밖을 가리키는 경로, 그 밖을 가리키는 링크는 `INVALID_CONFIG`(spec FR-024).
- `appearance` 값은 `types.yaml`의 `palette` 이름이다.
- 실수는 float64를 그대로 복원하는 `repr` 표기로 쓴다.

## `catalog.yaml` 예시

```yaml
format: motionlab-benchmark-catalog/1
types: types.yaml
cases:
  - type_id: open-space
    case_id: short-move
    display_name: "짧은 이동"
    description: "작업 공간 앞쪽에서 짧은 위치 이동"
    motion_intent: "TCP가 약 0.25 m 옆으로 이동"
    representative: true
    scene: {ref: scenes/open-space-short-move.yaml, scene_id: "open-space-short-move@sha256:0123456789ab", sha256: "sha256:..."}
    start_q: [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
    goal_tcp_pose: {position: [0.45, 0.20, 0.30], quaternion: [0.0, 0.7071, 0.7071, 0.0]}
    constraints: {}
    reference_goal_q: [-1.10, -1.45, 1.60, -1.72, -1.57, 0.40]
    expected_direct: VALID
    direct: {ref: cases/open-space/short-move/direct.yaml, sha256: "sha256:..."}
    reference: {ref: cases/open-space/short-move/reference.yaml, sha256: "sha256:..."}
    validation: {ref: cases/open-space/short-move/validation.yaml, sha256: "sha256:..."}
    approval: {ref: cases/open-space/short-move/approval.yaml, sha256: "sha256:..."}
    approval_status: approved
    appearance: {}            # 예: {table_top: beige, table_leg: brown}
    identity: {model_id: "ur5e@sha256:...", collision_policy_sha256: "sha256:...", tolerances_sha256: "sha256:..."}
```

(값은 형식 예시다. 실제 값은 제작·검증에서 정한다.)

## `types.yaml` 예시

```yaml
format: motionlab-benchmark-types/1
types:
  - {order: 1, type_id: open-space, title: "Open Space", expected_direct: VALID, intended_violation: null}
  - {order: 2, type_id: single-obstacle, title: "Single Obstacle", expected_direct: BLOCKED, intended_violation: obstacle}
  # ... 10개
palette:
  brown: [0.55, 0.38, 0.24, 1.0]
  beige: [0.80, 0.72, 0.58, 1.0]
  warm-gray: [0.58, 0.55, 0.50, 1.0]
  slate-blue: [0.30, 0.38, 0.52, 1.0]
```

## 참조 경로 (`cases/<type_id>/<case_id>/reference.yaml`)

기존 경로 형식에 `times`를 넣고 출처를 다음처럼 적는다(research R10).

```yaml
path_id: open-space.short-move.reference
scene: ../../../scenes/open-space-short-move.yaml
scene_id: open-space-short-move@sha256:0123456789ab
purpose: normal
waypoints: [[...], [...]]
times: [0.0, 1.8]
provenance:
  kind: benchmark_generated
  source_case: open-space/short-move
  trace_ref: benchmark/cases/open-space/short-move/validation.yaml
  author: MotionLab
  created_on: 2026-12-22
  basis: user_approval
  approval: {approved_by: 프로젝트 사용자, approved_on: 2026-12-22, scope: "공식 Benchmark", revalidation_ref: validation.yaml, min_distance_m: 0.05}
```

직접 연결 경로(`direct.yaml`)는 waypoint가 `[start_q, reference_goal_q]`이고 `purpose`는 `expected_direct`가 `VALID`면 `normal`,
`BLOCKED`면 `expected_collision`, `basis: analytic`이다.

## 서비스 설정의 `benchmark` 절 (`configs/service/default.yaml`)

| 키 | 타입 | 필수 | 의미 |
| --- | --- | --- | --- |
| `catalog` | 경로 | 예 | 공식 카탈로그 |
| `review` | 경로 | 아니오 | 검토 목록 |
| `show_review` | bool | 아니오(기본 `false`) | `true`이고 `review`가 있으면 검토 후보를 목록에 함께 보인다 |

이전 키 `cases`, `revalidation`, `paths`는 더 이상 받지 않는다(`INVALID_CONFIG`).
