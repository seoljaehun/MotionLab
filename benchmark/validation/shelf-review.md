# 유형 검토 보고: 06 Shelf (`shelf`)

- 작성: 2026-12-22T11:57:25.891281+00:00, Git `dabc63510d8249b90bdefd2871332d64697fa445` (미커밋 변경 있음)
- 명령: `python -m motionlab_casegen type-report shelf`
- 유형 기대 직접 판정(대표 사례): BLOCKED, 의도 위반: obstacle
- 목록: 공식 `catalog.yaml`, 검토 `review.yaml` (자산 위치 `benchmark`)
- 기준: specs/005-benchmark-case-generation/spec.md FR-033, data-model.md §TypeReview

## 실행 명령과 선택 순서

1. Core: `PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/review.yaml`
2. Viewer(Windows PowerShell): quickstart §4의 `run_viewer.py` 명령
3. [유형]에서 `Shelf` 유형을 고른 뒤 사례를 아래 순서로 하나씩 [적용]하고, `reference`·`direct` 경로를 기구학·물리 두 모드로 실행한다.
   1. `case/shelf/outside-to-compartment` — 선반 옆에서 칸 안으로
   2. `case/shelf/inter-level-move` — 아래 칸에서 위 칸으로
   3. `case/shelf/retract-and-reach` — 칸막이 옆 칸으로

사례별 제작 명령(검증 기록의 실행 명령):

- `case/shelf/outside-to-compartment`: `python -m motionlab_casegen validate experiment/benchmark-generation/shelf/outside-to-compartment/candidate.yaml`
- `case/shelf/inter-level-move`: `python -m motionlab_casegen validate experiment/benchmark-generation/shelf/inter-level-move/candidate.yaml`
- `case/shelf/retract-and-reach`: `python -m motionlab_casegen validate experiment/benchmark-generation/shelf/retract-and-reach/candidate.yaml`

## 사례 요약

| 사례 | 목록 | 이름 | 관찰 의도 | 직접 연결(기대/실제) | 위반 범주 | 최종 경로 | 물리 | 승인 상태 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `outside-to-compartment` | 공식 | 선반 옆에서 칸 안으로 | 팔을 당기며 선반 옆을 따라 올라가 앞쪽으로 빠져나온 뒤, 옆판을 돌아 칸 앞에서 곧게 뻗어 들어감 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |
| `inter-level-move` | 공식 | 아래 칸에서 위 칸으로 | 팔을 당겨 아래 칸에서 빠져나오고, 선반 앞에서 층 판 높이를 지나 올라간 뒤 위 칸으로 다시 뻗어 들어감 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |
| `retract-and-reach` | 공식 | 칸막이 옆 칸으로 | 팔을 당겨 왼쪽 칸에서 빠져나오고, 칸막이 앞을 옆으로 지난 뒤 오른쪽 칸으로 다시 뻗어 들어감 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |

기대 직접 판정과 근거(직접 연결 실행 전에 고정, spec FR-006):

- `outside-to-compartment`: BLOCKED — 시작점은 선반 옆 바깥, 목표점은 칸 안이라서 두 끝점을 잇는 움직임이 옆판을 가로지른다
- `inter-level-move`: BLOCKED — 시작점은 층 판 아래 칸 안, 목표점은 그 위 칸 안이라서 두 끝점을 잇는 움직임이 층 판을 가로지른다
- `retract-and-reach`: BLOCKED — 두 끝점이 칸막이 양쪽 칸 안에 있어 두 끝점을 잇는 움직임이 칸막이를 가로지른다

## 핵심 실측치

| 사례 | 위치 차이 (mm) | 방향 변화 (°) | 관절 경로 길이 (rad) | waypoint 수 | 우회량 (m) | 최소 거리 (m) | 형상쌍 | 관절 한계 여유 (°, 관절) | 참조 총시간 (s) | 물리 최종 관절 오차 (rad) | 탐색(방법·seed·경과 s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `outside-to-compartment` | 655.1 | 21.3 | 4.190 | 5 | 0.437 | 0.0269 | side_left – forearm_link/1 | 96.5 (J3) | 6.32 | 0.01477 | rrt_connect · 101 · 5.21 |
| `inter-level-move` | 467.5 | 17.8 | 3.411 | 4 | 0.254 | 0.0204 | board_2 – wrist_3_link/0 | 68.7 (J3) | 4.46 | 0.01570 | rrt_connect · 101 · 10.67 |
| `retract-and-reach` | 469.3 | 6.8 | 3.850 | 5 | 0.467 | 0.0202 | board_2 – wrist_3_link/0 | 64.4 (J3) | 5.84 | 0.00885 | rrt_connect · 101 · 4.65 |

## 사례 사이 차이 (spec FR-002)

| 사례 쌍 | 시작 TCP 위치 차 (mm) | 시작 방향 차 (°) | 목표 TCP 위치 차 (mm) | 목표 방향 차 (°) | 시작 관절 차 max (°) | 목표 관절 차 max (°) |
| --- | --- | --- | --- | --- | --- | --- |
| `outside-to-compartment` ↔ `inter-level-move` | 588.7 | 51.6 | 918.5 | 55.0 | 65.9 | 93.2 |
| `outside-to-compartment` ↔ `retract-and-reach` | 438.1 | 8.3 | 330.4 | 6.2 | 54.6 | 44.6 |
| `inter-level-move` ↔ `retract-and-reach` | 509.5 | 59.9 | 998.2 | 48.9 | 49.9 | 131.7 |

## 참고한 외부 Benchmark

없음

## 사용자 결정 기록

결정은 `record-approval`로 사례 폴더의 `approval.yaml`에 원문·일시와 함께 남고, 이전 결정은 `approval-<기록 시각>-<결정>.yaml`로 보존된다.

- `inter-level-move` `benchmark/cases/shelf/inter-level-move/approval-20261222T2034-revise.yaml`: revise — 결정 2026-12-22T20:34, 기록 2026-12-22T20:34, 원문 "inter-level-move랑 retract-and-reach는 수정이 필요 할 것 같아. 둘다 선반이 매니퓰레이터 본체랑 너무 떨어져있어. 좀더 가까이 붙여서 해주면 좋을 것 같아."
- `inter-level-move` `benchmark/cases/shelf/inter-level-move/approval.yaml`: approved — 결정 2026-12-22T20:57, 기록 2026-12-22T20:57, 원문 "승인하고 다음 narrow-passage 제작 진행해줘."
- `outside-to-compartment` `benchmark/cases/shelf/outside-to-compartment/approval.yaml`: approved — 결정 2026-12-22T20:34, 기록 2026-12-22T20:34, 원문 "outside-to-compartment는 괜찮으니까 승인하고,"
- `retract-and-reach` `benchmark/cases/shelf/retract-and-reach/approval-20261222T2034-revise.yaml`: revise — 결정 2026-12-22T20:34, 기록 2026-12-22T20:34, 원문 "inter-level-move랑 retract-and-reach는 수정이 필요 할 것 같아. 둘다 선반이 매니퓰레이터 본체랑 너무 떨어져있어. 좀더 가까이 붙여서 해주면 좋을 것 같아."
- `retract-and-reach` `benchmark/cases/shelf/retract-and-reach/approval.yaml`: approved — 결정 2026-12-22T20:57, 기록 2026-12-22T20:57, 원문 "승인하고 다음 narrow-passage 제작 진행해줘."

## 미해결 사항

- 없음
