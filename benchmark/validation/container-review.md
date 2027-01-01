# 유형 검토 보고: 08 Container (`container`)

- 작성: 2026-12-22T13:25:16.287313+00:00, Git `b017fd3d95855a34290746e4f2bc1abd397171f0` (미커밋 변경 있음)
- 명령: `python -m motionlab_casegen type-report container`
- 유형 기대 직접 판정(대표 사례): BLOCKED, 의도 위반: obstacle
- 목록: 공식 `catalog.yaml`, 검토 `review.yaml` (자산 위치 `benchmark`)
- 기준: specs/005-benchmark-case-generation/spec.md FR-033, data-model.md §TypeReview

## 실행 명령과 선택 순서

1. Core: `PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/review.yaml`
2. Viewer(Windows PowerShell): quickstart §4의 `run_viewer.py` 명령
3. [유형]에서 `Container` 유형을 고른 뒤 사례를 아래 순서로 하나씩 [적용]하고, `reference`·`direct` 경로를 기구학·물리 두 모드로 실행한다.
   1. `case/container/outside-to-inside` — 용기 바깥에서 안으로
   2. `case/container/inside-to-outside` — 용기 안에서 바깥으로
   3. `case/container/different-approach` — 옆이 열린 용기로 접근

사례별 제작 명령(검증 기록의 실행 명령):

- `case/container/outside-to-inside`: `python -m motionlab_casegen validate experiment/benchmark-generation/container/outside-to-inside/candidate.yaml`
- `case/container/inside-to-outside`: `python -m motionlab_casegen validate experiment/benchmark-generation/container/inside-to-outside/candidate.yaml`
- `case/container/different-approach`: `python -m motionlab_casegen validate experiment/benchmark-generation/container/different-approach/candidate.yaml`

## 사례 요약

| 사례 | 목록 | 이름 | 관찰 의도 | 직접 연결(기대/실제) | 위반 범주 | 최종 경로 | 물리 | 승인 상태 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `outside-to-inside` | 공식 | 용기 바깥에서 안으로 | 용기 옆 낮은 곳에서 몸 쪽으로 당기며 벽보다 높이 들어 올리고, 벽을 넘은 뒤 용기 안으로 내려감 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |
| `inside-to-outside` | 공식 | 용기 안에서 바깥으로 | 용기 안에서 위로 곧게 빠져나오고, 오른쪽 벽 위를 옆으로 넘은 뒤 벽 바깥의 낮은 곳으로 내려감 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |
| `different-approach` | 공식 | 옆이 열린 용기로 접근 | 윗면 위에서 열린 옆쪽으로 빠져나오고, 입구 높이로 내려온 뒤 손을 옆으로 돌려 용기 안으로 들어감 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |

기대 직접 판정과 근거(직접 연결 실행 전에 고정, spec FR-006):

- `outside-to-inside`: BLOCKED — 시작점은 왼쪽 벽 바깥의 벽보다 낮은 곳, 목표점은 용기 안이라서 두 끝점을 잇는 움직임이 왼쪽 벽을 가로지른다
- `inside-to-outside`: BLOCKED — 시작점은 용기 안, 목표점은 오른쪽 벽 바깥의 벽보다 낮은 곳이라서 두 끝점을 잇는 움직임이 오른쪽 벽을 가로지른다
- `different-approach`: BLOCKED — 시작점은 막힌 윗면 위, 목표점은 용기 안이라서 두 끝점을 잇는 움직임이 윗면을 가로지른다

## 핵심 실측치

| 사례 | 위치 차이 (mm) | 방향 변화 (°) | 관절 경로 길이 (rad) | waypoint 수 | 우회량 (m) | 최소 거리 (m) | 형상쌍 | 관절 한계 여유 (°, 관절) | 참조 총시간 (s) | 물리 최종 관절 오차 (rad) | 탐색(방법·seed·경과 s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `outside-to-inside` | 511.8 | 48.5 | 1.616 | 3 | 0.233 | 0.0222 | wall_left – wrist_1_link/0 | 66.7 (J3) | 2.12 | 0.01262 | rrt_connect · 101 · 2.19 |
| `inside-to-outside` | 387.3 | 93.7 | 2.292 | 4 | 0.344 | 0.0283 | wall_right – wrist_1_link/0 | 60.0 (J3) | 3.56 | 0.01334 | rrt_connect · 101 · 2.48 |
| `different-approach` | 327.5 | 123.5 | 4.604 | 4 | 0.579 | 0.0204 | panel_top – wrist_1_link/0 | 77.4 (J3) | 6.83 | 0.01412 | rrt_connect · 101 · 3.62 |

## 사례 사이 차이 (spec FR-002)

| 사례 쌍 | 시작 TCP 위치 차 (mm) | 시작 방향 차 (°) | 목표 TCP 위치 차 (mm) | 목표 방향 차 (°) | 시작 관절 차 max (°) | 목표 관절 차 max (°) |
| --- | --- | --- | --- | --- | --- | --- |
| `outside-to-inside` ↔ `inside-to-outside` | 1259.2 | 143.7 | 1062.9 | 148.6 | 143.6 | 138.4 |
| `outside-to-inside` ↔ `different-approach` | 802.7 | 113.6 | 259.9 | 93.9 | 97.3 | 80.6 |
| `inside-to-outside` ↔ `different-approach` | 1138.1 | 157.1 | 1070.5 | 132.6 | 211.7 | 129.7 |

## 참고한 외부 Benchmark

없음

## 사용자 결정 기록

결정은 `record-approval`로 사례 폴더의 `approval.yaml`에 원문·일시와 함께 남고, 이전 결정은 `approval-<기록 시각>-<결정>.yaml`로 보존된다.

- `different-approach` `benchmark/cases/container/different-approach/approval.yaml`: approved — 결정 2026-12-22T22:25, 기록 2026-12-22T22:25, 원문 "승인하고 다음 self-collision 제작 진행해줘."
- `inside-to-outside` `benchmark/cases/container/inside-to-outside/approval.yaml`: approved — 결정 2026-12-22T22:25, 기록 2026-12-22T22:25, 원문 "승인하고 다음 self-collision 제작 진행해줘."
- `outside-to-inside` `benchmark/cases/container/outside-to-inside/approval.yaml`: approved — 결정 2026-12-22T22:25, 기록 2026-12-22T22:25, 원문 "승인하고 다음 self-collision 제작 진행해줘."

## 미해결 사항

- 없음
