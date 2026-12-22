# 유형 검토 보고: 07 Narrow Passage (`narrow-passage`)

- 작성: 2026-12-22T12:46:47.442489+00:00, Git `c8931d6bd51470aad99a334359199db8f4d05d17` (미커밋 변경 있음)
- 명령: `python -m motionlab_casegen type-report narrow-passage`
- 유형 기대 직접 판정(대표 사례): BLOCKED, 의도 위반: obstacle
- 목록: 공식 `catalog.yaml`, 검토 `review.yaml` (자산 위치 `benchmark`)
- 기준: specs/005-benchmark-case-generation/spec.md FR-033, data-model.md §TypeReview

## 실행 명령과 선택 순서

1. Core: `PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/review.yaml`
2. Viewer(Windows PowerShell): quickstart §4의 `run_viewer.py` 명령
3. [유형]에서 `Narrow Passage` 유형을 고른 뒤 사례를 아래 순서로 하나씩 [적용]하고, `reference`·`direct` 경로를 기구학·물리 두 모드로 실행한다.
   1. `case/narrow-passage/through-passage` — 벽의 창을 지나 뒤쪽으로
   2. `case/narrow-passage/enter-passage` — 지붕 위에서 통로 안으로
   3. `case/narrow-passage/directional-passage` — 비스듬한 틈으로 방향 맞춰 들어가기

사례별 제작 명령(검증 기록의 실행 명령):

- `case/narrow-passage/through-passage`: `python -m motionlab_casegen validate experiment/benchmark-generation/narrow-passage/through-passage/candidate.yaml`
- `case/narrow-passage/enter-passage`: `python -m motionlab_casegen validate experiment/benchmark-generation/narrow-passage/enter-passage/candidate.yaml`
- `case/narrow-passage/directional-passage`: `python -m motionlab_casegen validate experiment/benchmark-generation/narrow-passage/directional-passage/candidate.yaml`

## 사례 요약

| 사례 | 목록 | 이름 | 관찰 의도 | 직접 연결(기대/실제) | 위반 범주 | 최종 경로 | 물리 | 승인 상태 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `through-passage` | 공식 | 벽의 창을 지나 뒤쪽으로 | 벽 앞에서 손을 창 높이까지 올리며 창 정면에 맞춘 뒤, 창을 곧게 지나 벽 뒤로 뻗음 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |
| `enter-passage` | 공식 | 지붕 위에서 통로 안으로 | 지붕 위에서 팔을 당겨 통로 앞으로 빠져나오고, 입구 높이로 내려온 뒤 통로 안으로 뻗어 들어감 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |
| `directional-passage` | 공식 | 비스듬한 틈으로 방향 맞춰 들어가기 | 벽을 따라 팔을 당겨 앞으로 빠져나오고, 벽 끝을 돌아 틈이 기운 방향에 손을 맞춘 뒤 비스듬히 들어감 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |

기대 직접 판정과 근거(직접 연결 실행 전에 고정, spec FR-006):

- `through-passage`: BLOCKED — 시작점은 창 왼쪽 아래의 벽 앞, 목표점은 벽 뒤라서 두 끝점을 잇는 움직임이 창 옆의 벽을 가로지른다
- `enter-passage`: BLOCKED — 시작점은 지붕 위, 목표점은 지붕 아래 통로 안이라서 두 끝점을 잇는 움직임이 지붕을 가로지른다
- `directional-passage`: BLOCKED — 시작점은 왼쪽 벽 바깥, 목표점은 두 벽 사이라서 두 끝점을 잇는 움직임이 왼쪽 벽을 가로지른다

## 핵심 실측치

| 사례 | 위치 차이 (mm) | 방향 변화 (°) | 관절 경로 길이 (rad) | waypoint 수 | 우회량 (m) | 최소 거리 (m) | 형상쌍 | 관절 한계 여유 (°, 관절) | 참조 총시간 (s) | 물리 최종 관절 오차 (rad) | 탐색(방법·seed·경과 s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `through-passage` | 531.7 | 36.8 | 1.864 | 3 | 0.151 | 0.0248 | wall_left – wrist_3_link/0 | 39.4 (J3) | 2.41 | 0.01496 | rrt_connect · 101 · 2.88 |
| `enter-passage` | 326.7 | 47.9 | 3.764 | 4 | 0.394 | 0.0254 | roof – wrist_3_link/0 | 75.6 (J1) | 5.59 | 0.01218 | rrt_connect · 101 · 9.91 |
| `directional-passage` | 432.2 | 57.5 | 3.692 | 4 | 0.426 | 0.0228 | wrist_1_link/0 – wrist_3_link/0 | 80.1 (J3) | 5.12 | 0.01459 | rrt_connect · 101 · 5.00 |

## 통로 치수와 링크 여유

| 사례 | 폭 (m) | 높이 (m) | 길이 (m) | 통로 장애물까지 최소 거리 (m, 링크) | 링크별 최소 거리 (m) |
| --- | --- | --- | --- | --- | --- |
| `through-passage` | 0.309 | 0.317 | 0.040 | wall_left 0.0248 (wrist_3_link), wall_right 0.0268 (wrist_1_link), sill 0.0676 (wrist_2_link), lintel 0.0325 (wrist_3_link) | wrist_3_link 0.0248, wrist_1_link 0.0268, wrist_2_link 0.0333, forearm_link 0.0440, upper_arm_link 0.2354, shoulder_link 0.4010 |
| `enter-passage` | 0.328 | — | 0.254 | wall_left 0.0462 (wrist_3_link), wall_right 0.0496 (wrist_1_link) | wrist_3_link 0.0462, wrist_1_link 0.0496, wrist_2_link 0.0505, forearm_link 0.0521, upper_arm_link 0.2772, shoulder_link 0.4549 |
| `directional-passage` | 0.299 | — | 0.304 | wall_left 0.0233 (wrist_3_link), wall_right 0.0274 (forearm_link) | wrist_3_link 0.0233, wrist_1_link 0.0242, forearm_link 0.0274, wrist_2_link 0.0340, upper_arm_link 0.2492, shoulder_link 0.3410 |

## 사례 사이 차이 (spec FR-002)

| 사례 쌍 | 시작 TCP 위치 차 (mm) | 시작 방향 차 (°) | 목표 TCP 위치 차 (mm) | 목표 방향 차 (°) | 시작 관절 차 max (°) | 목표 관절 차 max (°) |
| --- | --- | --- | --- | --- | --- | --- |
| `through-passage` ↔ `enter-passage` | 602.6 | 25.6 | 306.1 | 15.6 | 345.0 | 333.1 |
| `through-passage` ↔ `directional-passage` | 1227.0 | 115.8 | 1245.1 | 113.9 | 216.1 | 204.7 |
| `enter-passage` ↔ `directional-passage` | 1429.1 | 100.3 | 1098.6 | 98.3 | 128.9 | 128.4 |

## 참고한 외부 Benchmark

없음

## 사용자 결정 기록

결정은 `record-approval`로 사례 폴더의 `approval.yaml`에 원문·일시와 함께 남고, 이전 결정은 `approval-<기록 시각>-<결정>.yaml`로 보존된다.

- `directional-passage` `benchmark/cases/narrow-passage/directional-passage/approval.yaml`: approved — 결정 2026-12-22T21:46, 기록 2026-12-22T21:46, 원문 "승인하고 다음 container 제작 진행해줘."
- `enter-passage` `benchmark/cases/narrow-passage/enter-passage/approval.yaml`: approved — 결정 2026-12-22T21:46, 기록 2026-12-22T21:46, 원문 "승인하고 다음 container 제작 진행해줘."
- `through-passage` `benchmark/cases/narrow-passage/through-passage/approval.yaml`: approved — 결정 2026-12-22T21:46, 기록 2026-12-22T21:46, 원문 "승인하고 다음 container 제작 진행해줘."

## 미해결 사항

- 없음
