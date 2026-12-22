# 유형 검토 보고: 02 Single Obstacle (`single-obstacle`)

- 작성: 2026-12-22T06:46:36.407370+00:00, Git `3dd21732fddb7c267650a3c17044fb019c9a416b` (미커밋 변경 있음)
- 명령: `python -m motionlab_casegen type-report single-obstacle`
- 유형 기대 직접 판정(대표 사례): BLOCKED, 의도 위반: obstacle
- 목록: 공식 `catalog.yaml`, 검토 `review.yaml` (자산 위치 `benchmark`)
- 기준: specs/005-benchmark-case-generation/spec.md FR-033, data-model.md §TypeReview

## 실행 명령과 선택 순서

1. Core: `PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/review.yaml`
2. Viewer(Windows PowerShell): quickstart §4의 `run_viewer.py` 명령
3. [유형]에서 `Single Obstacle` 유형을 고른 뒤 사례를 아래 순서로 하나씩 [적용]하고, `reference`·`direct` 경로를 기구학·물리 두 모드로 실행한다.
   1. `case/single-obstacle/box-side-detour` — 상자 옆으로 우회
   2. `case/single-obstacle/cylinder-detour` — 원기둥 우회
   3. `case/single-obstacle/box-overpass` — 상자 위로 넘기

사례별 제작 명령(검증 기록의 실행 명령):

- `case/single-obstacle/box-side-detour`: `python -m motionlab_casegen validate experiment/benchmark-generation/single-obstacle/box-side-detour/candidate.yaml`
- `case/single-obstacle/cylinder-detour`: `python -m motionlab_casegen validate experiment/benchmark-generation/single-obstacle/cylinder-detour/candidate.yaml`
- `case/single-obstacle/box-overpass`: `python -m motionlab_casegen validate experiment/benchmark-generation/single-obstacle/box-overpass/candidate.yaml`

## 사례 요약

| 사례 | 목록 | 이름 | 관찰 의도 | 직접 연결(기대/실제) | 위반 범주 | 최종 경로 | 물리 | 승인 상태 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `box-side-detour` | 공식 | 상자 옆으로 우회 | 팔을 몸쪽으로 당겨 상자와 베이스 사이로 지나 반대쪽으로 이동 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |
| `cylinder-detour` | 공식 | 원기둥 우회 | 팔을 접으며 들어 올려 원기둥 안쪽을 지난 뒤 다시 뻗음 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |
| `box-overpass` | 공식 | 상자 위로 넘기 | 공구를 상자 윗면보다 높이 들어 넘긴 뒤 다시 내림 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |

## 핵심 실측치

| 사례 | 위치 차이 (mm) | 방향 변화 (°) | 관절 경로 길이 (rad) | waypoint 수 | 우회량 (m) | 최소 거리 (m) | 형상쌍 | 관절 한계 여유 (°, 관절) | 참조 총시간 (s) | 물리 최종 관절 오차 (rad) | 탐색(방법·seed·경과 s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `box-side-detour` | 844.0 | 0.0 | 2.991 | 3 | 0.276 | 0.0225 | parcel – wrist_2_link/1 | 89.0 (J3) | 4.03 | 0.01217 | rrt_connect · 101 · 4.86 |
| `cylinder-detour` | 784.5 | 0.0 | 3.211 | 3 | 0.566 | 0.0286 | drum – wrist_1_link/0 | 84.6 (J3) | 3.55 | 0.00815 | rrt_connect · 101 · 6.49 |
| `box-overpass` | 897.2 | 0.0 | 2.494 | 3 | 0.168 | 0.0223 | parcel – wrist_1_link/0 | 92.6 (J3) | 3.77 | 0.01681 | rrt_connect · 101 · 3.88 |

## 사례 사이 차이 (spec FR-002)

| 사례 쌍 | 시작 TCP 위치 차 (mm) | 시작 방향 차 (°) | 목표 TCP 위치 차 (mm) | 목표 방향 차 (°) | 시작 관절 차 max (°) | 목표 관절 차 max (°) |
| --- | --- | --- | --- | --- | --- | --- |
| `box-side-detour` ↔ `cylinder-detour` | 139.4 | 0.0 | 1097.7 | 0.0 | 12.7 | 169.9 |
| `box-side-detour` ↔ `box-overpass` | 87.5 | 0.0 | 159.1 | 0.0 | 9.9 | 16.2 |
| `cylinder-detour` ↔ `box-overpass` | 199.7 | 0.0 | 1186.9 | 0.0 | 13.4 | 164.2 |

## 참고한 외부 Benchmark

없음

## 사용자 결정 기록

결정은 `record-approval`로 사례 폴더의 `approval.yaml`에 원문·일시와 함께 남고, 이전 결정은 `approval-<기록 시각>-<결정>.yaml`로 보존된다.

- `box-overpass` `benchmark/cases/single-obstacle/box-overpass/approval-20261222T1516-revise.yaml`: revise — 결정 2026-12-22T15:16, 기록 2026-12-22T15:16, 원문 "box-overpass에서는 박스의 높이가 좀더 컷으면 좋겠어. 이것도 마찬가지로 매니퓰레이터다 박스를 위로 넘어갈 때 좀더 자세변화가 크도록 높이를 올려줬으면 좋겠어. 나머지 출발, 도착 점이나 가로세로 크기는 괜찮아. 너무 과하게 가까이하거나 높이진 말고 적절하게 조절해줘."
- `box-overpass` `benchmark/cases/single-obstacle/box-overpass/approval-20261222T1534-revise.yaml`: revise — 결정 2026-12-22T15:34, 기록 2026-12-22T15:34, 원문 "box-side랑 box-overpass 두 경우에는 목표점을 지나쳤다 돌아오는 동작이 있는데, 이걸 좀 수정해줄래? 지나쳤다 돌아오지 말고 바로 목표점으로 가도록 해줘. 전체적으로 물체 위치나 시작, 목표점은 괜찮아보여. 근데 위 사항을 수정하는 과정에서 물체 위치, 크기 및 시작, 목표점을 수정해도 괜찮아. 우리의 목표는 사용자가 봤을 때 매끄럽고 불필요한 동작없이 장애물을 우회한다는 걸 보여주는 거니까"
- `box-overpass` `benchmark/cases/single-obstacle/box-overpass/approval.yaml`: approved — 결정 2026-12-22T15:46, 기록 2026-12-22T15:46, 원문 "세 사례 모두 승인."
- `box-side-detour` `benchmark/cases/single-obstacle/box-side-detour/approval-20261222T1516-revise.yaml`: revise — 결정 2026-12-22T15:16, 기록 2026-12-22T15:16, 원문 "box-side, cylinder에서는 각각의 박스와 실린더가 매니퓰레이터 본체와 좀더 가까웠으면 좋겠어. 즉 매니퓰레이터 본체와 좀더 가까워서 박스랑 실린더를 우회할 때 좀더 매니퓰레이터의 자세가 크게 변하도록 해줬으면 좋겠어. 시작점과 끝점은 좋은 것 같아. 너무 과하게 가까이하거나 높이진 말고 적절하게 조절해줘."
- `box-side-detour` `benchmark/cases/single-obstacle/box-side-detour/approval-20261222T1534-revise.yaml`: revise — 결정 2026-12-22T15:34, 기록 2026-12-22T15:34, 원문 "box-side랑 box-overpass 두 경우에는 목표점을 지나쳤다 돌아오는 동작이 있는데, 이걸 좀 수정해줄래? 지나쳤다 돌아오지 말고 바로 목표점으로 가도록 해줘. 전체적으로 물체 위치나 시작, 목표점은 괜찮아보여. 근데 위 사항을 수정하는 과정에서 물체 위치, 크기 및 시작, 목표점을 수정해도 괜찮아. 우리의 목표는 사용자가 봤을 때 매끄럽고 불필요한 동작없이 장애물을 우회한다는 걸 보여주는 거니까"
- `box-side-detour` `benchmark/cases/single-obstacle/box-side-detour/approval.yaml`: approved — 결정 2026-12-22T15:46, 기록 2026-12-22T15:46, 원문 "세 사례 모두 승인."
- `cylinder-detour` `benchmark/cases/single-obstacle/cylinder-detour/approval-20261222T1516-revise.yaml`: revise — 결정 2026-12-22T15:16, 기록 2026-12-22T15:16, 원문 "box-side, cylinder에서는 각각의 박스와 실린더가 매니퓰레이터 본체와 좀더 가까웠으면 좋겠어. 즉 매니퓰레이터 본체와 좀더 가까워서 박스랑 실린더를 우회할 때 좀더 매니퓰레이터의 자세가 크게 변하도록 해줬으면 좋겠어. 시작점과 끝점은 좋은 것 같아. 너무 과하게 가까이하거나 높이진 말고 적절하게 조절해줘."
- `cylinder-detour` `benchmark/cases/single-obstacle/cylinder-detour/approval-20261222T1534-revise.yaml`: revise — 결정 2026-12-22T15:34, 기록 2026-12-22T15:34, 원문 "cyinder는 전체적으로 괜찮은데 중간에 마지막 끝관절 쪽이 과도하게 꺾이는 부분이 있는 것 같은데 이것도 수정해줘. 전체적으로 물체 위치나 시작, 목표점은 괜찮아보여. 근데 위 사항을 수정하는 과정에서 물체 위치, 크기 및 시작, 목표점을 수정해도 괜찮아. 우리의 목표는 사용자가 봤을 때 매끄럽고 불필요한 동작없이 장애물을 우회한다는 걸 보여주는 거니까"
- `cylinder-detour` `benchmark/cases/single-obstacle/cylinder-detour/approval.yaml`: approved — 결정 2026-12-22T15:46, 기록 2026-12-22T15:46, 원문 "세 사례 모두 승인."

## 미해결 사항

- 없음
