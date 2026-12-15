# Contract: 경로 파일 (YAML)

필드와 검증 규칙은 [data-model.md](../data-model.md) §재생 입력이 정본이다. 이 문서는 파일 형식과 예시만 보인다.

## 파일 규칙

- 인코딩 UTF-8, 확장자 `.yaml`. 위치는 Benchmark 경로 `benchmark/e01_v6/paths/`, 그 밖의 경로 `configs/paths/`, 시험용 `tests/fixtures/paths/`.
- `provenance.source_case`가 있으면 `provenance.trace_ref`가 필수다(data-model §PathProvenance). 없거나 사례 ID가 다르면 `INVALID_PATH`.
- `basis: user_approval`을 쓰는 Benchmark 정상 후보는 기구학 재검증 때 `approval`을 생략할 수 있다. 승인 후에 두 모드 합격 시험에 사용한다.
- 최상위 키는 `path_id`, `scene`, `scene_id`, `purpose`, `waypoints`, `times`, `provenance`만 허용한다. 알 수 없는 키·중복 키·타입 불일치는 `INVALID_PATH`.
- `scene`은 장면 정의 파일 경로(이 파일 기준 상대 경로). 불러온 장면의 `scene_id`가 파일의 `scene_id`와 다르면 `MODEL_SCENE_MISMATCH`.
  `model_id`는 장면 ID에 포함되므로 따로 적지 않는다(001 data-model §식별자).
- 각도 rad, 시간 s(내부 단위).

## 예시: 수작업 정상 재생 경로

```yaml
path_id: dev-obs-box-simple-via-1
scene: ../scenes/dev-obs-box-simple.yaml
scene_id: dev-obs-box-simple@sha256:0123456789ab
purpose: normal
waypoints:
  - [-2.4481, -1.7870, 2.1071, -0.6139, -1.9640, 0.2337]   # 원본 q_start
  - [-2.3000, -1.2000, 1.9000, -1.4000, -1.7000, -0.1000]  # 경유점
  - [-2.1976, -0.9079, 1.8387, -2.1042, -1.3861, -0.4795]  # 원본 q_goal
# times 생략: 실행 설정의 시간표 규칙으로 시간화한다
provenance:
  kind: hand_authored
  source_case: DEV-OBS-BOX-simple
  trace_ref: benchmark/e01_v6/revalidation.csv#DEV-OBS-BOX-simple
  author: "<작성자>"
  created_on: 2026-12-15
  basis: user_approval
  approval:
    approved_by: "<승인자>"
    approved_on: 2026-12-15
    scope: "정상 재생 합격 시험(두 모드)"
    revalidation_ref: "runs/<RunId>"
    min_distance_m: 0.045  # research R13의 기준 거리(고정 쌍 제외)
```

(값은 형식 예시다. 실제 경로는 구현 중 작성하고 재검증·승인을 거친다.)

## 예시: 기대 충돌 경로 (원본 기대 결과가 근거)

```yaml
path_id: edge-hit-obs-simple-direct
scene: ../scenes/edge-hit-obs-simple.yaml
scene_id: edge-hit-obs-simple@sha256:0123456789ab
purpose: expected_collision
waypoints:
  - [ ... ]   # 원본 q_start
  - [ ... ]   # 원본 q_goal
provenance:
  kind: benchmark_direct
  source_case: EDGE-HIT-OBS-simple
  trace_ref: benchmark/e01_v6/revalidation.csv#EDGE-HIT-OBS-simple
  author: "benchmark conversion"
  created_on: 2026-12-15
  basis: benchmark_expectation
```

## 예시: 시간 정보가 있는 시험 경로

```yaml
path_id: fixture-hold
scene: ../scenes/default.yaml
scene_id: default@sha256:0123456789ab
purpose: test
waypoints:
  - [0.0, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
  - [0.0, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
  - [0.2, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
times: [0.0, 0.5, 1.5]
provenance: {kind: test_fixture, author: "tests", created_on: 2026-12-15, basis: analytic}
```
