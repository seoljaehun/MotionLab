# 유형 검토 보고: 03 Barrier (`barrier`)

- 작성: 2026-12-22T07:24:11.211169+00:00, Git `8f6f574028600f500ee2f892993045336333fbff` (미커밋 변경 있음)
- 명령: `python -m motionlab_casegen type-report barrier`
- 유형 기대 직접 판정(대표 사례): BLOCKED, 의도 위반: obstacle
- 목록: 공식 `catalog.yaml`, 검토 `review.yaml` (자산 위치 `benchmark`)
- 기준: specs/005-benchmark-case-generation/spec.md FR-033, data-model.md §TypeReview

## 실행 명령과 선택 순서

1. Core: `PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/review.yaml`
2. Viewer(Windows PowerShell): quickstart §4의 `run_viewer.py` 명령
3. [유형]에서 `Barrier` 유형을 고른 뒤 사례를 아래 순서로 하나씩 [적용]하고, `reference`·`direct` 경로를 기구학·물리 두 모드로 실행한다.
   1. `case/barrier/alternative-side` — 벽 옆으로 들어오기
   2. `case/barrier/around-edge` — 벽 끝 돌아가기
   3. `case/barrier/over-barrier` — 벽 위로 넘기

사례별 제작 명령(검증 기록의 실행 명령):

- `case/barrier/alternative-side`: `python -m motionlab_casegen validate experiment/benchmark-generation/barrier/alternative-side/candidate.yaml`
- `case/barrier/around-edge`: `python -m motionlab_casegen validate experiment/benchmark-generation/barrier/around-edge/candidate.yaml`
- `case/barrier/over-barrier`: `python -m motionlab_casegen validate experiment/benchmark-generation/barrier/over-barrier/candidate.yaml`

## 사례 요약

| 사례 | 목록 | 이름 | 관찰 의도 | 직접 연결(기대/실제) | 위반 범주 | 최종 경로 | 물리 | 승인 상태 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `alternative-side` | 공식 | 벽 옆으로 들어오기 | 뻗은 팔을 접으며 벽의 왼쪽 끝을 돌아 벽 안쪽의 좁은 앞공간으로 들어옴 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |
| `around-edge` | 공식 | 벽 끝 돌아가기 | 팔을 접어 올려 칸막이의 로봇 쪽 끝을 돌아 반대편에서 다시 뻗음 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |
| `over-barrier` | 공식 | 벽 위로 넘기 | 벽이 로봇 가까이까지 이어져 돌아갈 틈이 없으므로 팔을 들어 벽 위로 넘긴 뒤 다시 내림 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |

## 핵심 실측치

| 사례 | 위치 차이 (mm) | 방향 변화 (°) | 관절 경로 길이 (rad) | waypoint 수 | 우회량 (m) | 최소 거리 (m) | 형상쌍 | 관절 한계 여유 (°, 관절) | 참조 총시간 (s) | 물리 최종 관절 오차 (rad) | 탐색(방법·seed·경과 s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `alternative-side` | 783.3 | 0.0 | 3.353 | 3 | 0.374 | 0.0394 | pose_base_proxy – upper_arm_link/1 | 62.2 (J3) | 4.93 | 0.00792 | rrt_connect · 101 · 2.70 |
| `around-edge` | 851.2 | 0.0 | 3.559 | 4 | 0.815 | 0.0310 | wall – wrist_3_link/0 | 101.5 (J3) | 5.51 | 0.01908 | rrt_connect · 101 · 3.56 |
| `over-barrier` | 614.6 | 0.0 | 2.610 | 4 | 0.707 | 0.0346 | wall – forearm_link/1 | 70.0 (J3) | 3.98 | 0.01407 | rrt_connect · 101 · 3.46 |

## 사례 사이 차이 (spec FR-002)

| 사례 쌍 | 시작 TCP 위치 차 (mm) | 시작 방향 차 (°) | 목표 TCP 위치 차 (mm) | 목표 방향 차 (°) | 시작 관절 차 max (°) | 목표 관절 차 max (°) |
| --- | --- | --- | --- | --- | --- | --- |
| `alternative-side` ↔ `around-edge` | 548.0 | 35.0 | 903.8 | 35.0 | 78.7 | 120.3 |
| `alternative-side` ↔ `over-barrier` | 1373.1 | 60.0 | 914.9 | 60.0 | 165.4 | 139.4 |
| `around-edge` ↔ `over-barrier` | 1109.4 | 95.0 | 1040.6 | 95.0 | 121.7 | 259.8 |

## 참고한 외부 Benchmark

없음

## 사용자 결정 기록

결정은 `record-approval`로 사례 폴더의 `approval.yaml`에 원문·일시와 함께 남고, 이전 결정은 `approval-<기록 시각>-<결정>.yaml`로 보존된다.

- `alternative-side` `benchmark/cases/barrier/alternative-side/approval.yaml`: approved — 결정 2026-12-22T16:13, 기록 2026-12-22T16:13, 원문 "aiternative-side는 완벽해. 이건 승인해줘."
- `around-edge` `benchmark/cases/barrier/around-edge/approval-20261222T1613-revise.yaml`: revise — 결정 2026-12-22T16:13, 기록 2026-12-22T16:13, 원문 "이 이미지를 보면 around-edge에서 출발점과 목표점이 벽으로 안가려져. 그래서 사용자가 봤을 때는 벽 끝을 돌아가는 느낌이 안들어. 그래서 벽을 매니퓰레이터 본체쪽으로 좀더 길게 늘려서 출발점과 도착점이 서로 벽에 막혀서 안보이도록 해줘."
- `around-edge` `benchmark/cases/barrier/around-edge/approval.yaml`: approved — 결정 2026-12-22T16:24, 기록 2026-12-22T16:24, 원문 "둘 다 승인. cluttered-space로 넘어가줘"
- `over-barrier` `benchmark/cases/barrier/over-barrier/approval-20261222T1613-revise.yaml`: revise — 결정 2026-12-22T16:13, 기록 2026-12-22T16:13, 원문 "over-barrier도 벽의 높이를 좀더 높이거나 출발점, 도착점의 위치 높이는 낮추거나 해줘."
- `over-barrier` `benchmark/cases/barrier/over-barrier/approval.yaml`: approved — 결정 2026-12-22T16:24, 기록 2026-12-22T16:24, 원문 "둘 다 승인. cluttered-space로 넘어가줘"

## 미해결 사항

- 없음
