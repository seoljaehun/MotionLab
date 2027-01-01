# 유형 검토 보고: 05 Tabletop (`tabletop`)

- 작성: 2026-12-22T10:49:50.510012+00:00, Git `3c2ac60222f11c9c53a1b94ed62358b9512acfb7` (미커밋 변경 있음)
- 명령: `python -m motionlab_casegen type-report tabletop`
- 유형 기대 직접 판정(대표 사례): 사례별, 의도 위반: obstacle
- 목록: 공식 `catalog.yaml`, 검토 `review.yaml` (자산 위치 `benchmark`)
- 기준: specs/005-benchmark-case-generation/spec.md FR-033, data-model.md §TypeReview

## 실행 명령과 선택 순서

1. Core: `PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/review.yaml`
2. Viewer(Windows PowerShell): quickstart §4의 `run_viewer.py` 명령
3. [유형]에서 `Tabletop` 유형을 고른 뒤 사례를 아래 순서로 하나씩 [적용]하고, `reference`·`direct` 경로를 기구학·물리 두 모드로 실행한다.
   1. `case/tabletop/below-to-above` — 작업대 밑에서 위로
   2. `case/tabletop/object-detour` — 상판 위 물체 돌아가기
   3. `case/tabletop/table-approach` — 바닥 옆에서 상판 물체 사이로

사례별 제작 명령(검증 기록의 실행 명령):

- `case/tabletop/below-to-above`: `python -m motionlab_casegen validate experiment/benchmark-generation/tabletop/below-to-above/candidate.yaml`
- `case/tabletop/object-detour`: `python -m motionlab_casegen validate experiment/benchmark-generation/tabletop/object-detour/candidate.yaml`
- `case/tabletop/table-approach`: `python -m motionlab_casegen validate experiment/benchmark-generation/tabletop/table-approach/candidate.yaml`

## 사례 요약

| 사례 | 목록 | 이름 | 관찰 의도 | 직접 연결(기대/실제) | 위반 범주 | 최종 경로 | 물리 | 승인 상태 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `below-to-above` | 공식 | 작업대 밑에서 위로 | 팔을 당겨 작업대 밑에서 앞으로 빠져나온 뒤 앞 가장자리를 돌아 올라가 상판 위로 다시 뻗음 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |
| `object-detour` | 공식 | 상판 위 물체 돌아가기 | 팔을 당겨 높은 물체의 로봇 쪽을 돌고, 다시 뻗어 상자를 넘은 뒤 반대쪽 상판 가까이 내려감 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |
| `table-approach` | 공식 | 바닥 옆에서 상판 물체 사이로 | 작업대 옆을 따라 올라간 뒤 팔을 당겨 원기둥을 피해 상판 위로 건너가고, 다시 뻗으며 원기둥과 상자 사이로 내려감 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |

기대 직접 판정과 근거(직접 연결 실행 전에 고정, spec FR-006):

- `below-to-above`: BLOCKED — 시작점은 상판 아래, 목표점은 상판 위라서 두 끝점을 잇는 움직임이 상판을 가로지른다
- `object-detour`: BLOCKED — 두 끝점이 물체 윗면보다 낮고 두 끝점을 잇는 회전이 높은 물체와 상자를 가로지른다
- `table-approach`: BLOCKED — 시작점이 상판보다 낮은 작업대 옆이고 목표점은 물체 윗면보다 낮은 상판 위라서 두 끝점을 잇는 움직임이 작업대와 원기둥을 가로지른다

## 핵심 실측치

| 사례 | 위치 차이 (mm) | 방향 변화 (°) | 관절 경로 길이 (rad) | waypoint 수 | 우회량 (m) | 최소 거리 (m) | 형상쌍 | 관절 한계 여유 (°, 관절) | 참조 총시간 (s) | 물리 최종 관절 오차 (rad) | 탐색(방법·seed·경과 s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `below-to-above` | 382.0 | 6.8 | 3.435 | 5 | 0.388 | 0.0225 | table – wrist_3_link/0 | 79.5 (J3) | 5.06 | 0.01568 | rrt_connect · 101 · 11.85 |
| `object-detour` | 756.0 | 60.6 | 2.609 | 5 | 0.288 | 0.0277 | post – wrist_2_link/1 | 46.9 (J1) | 3.42 | 0.01946 | rrt_connect · 101 · 5.36 |
| `table-approach` | 600.9 | 53.6 | 1.679 | 4 | 0.343 | 0.0245 | table – wrist_1_link/0 | 82.7 (J3) | 2.45 | 0.01113 | rrt_connect · 101 · 1.71 |

## 사례 사이 차이 (spec FR-002)

| 사례 쌍 | 시작 TCP 위치 차 (mm) | 시작 방향 차 (°) | 목표 TCP 위치 차 (mm) | 목표 방향 차 (°) | 시작 관절 차 max (°) | 목표 관절 차 max (°) |
| --- | --- | --- | --- | --- | --- | --- |
| `below-to-above` ↔ `object-detour` | 642.8 | 53.0 | 179.7 | 0.7 | 307.0 | 360.7 |
| `below-to-above` ↔ `table-approach` | 831.9 | 75.2 | 1084.2 | 122.0 | 75.2 | 122.0 |
| `object-detour` ↔ `table-approach` | 1326.5 | 128.2 | 1137.4 | 121.3 | 231.8 | 238.7 |

## 참고한 외부 Benchmark

없음

## 사용자 결정 기록

결정은 `record-approval`로 사례 폴더의 `approval.yaml`에 원문·일시와 함께 남고, 이전 결정은 `approval-<기록 시각>-<결정>.yaml`로 보존된다.

- `below-to-above` `benchmark/cases/tabletop/below-to-above/approval.yaml`: approved — 결정 2026-12-22T19:31, 기록 2026-12-22T19:31, 원문 "below-to-above, object-detour는 다 좋아 이대로 승인해줘."
- `object-detour` `benchmark/cases/tabletop/object-detour/approval.yaml`: approved — 결정 2026-12-22T19:31, 기록 2026-12-22T19:31, 원문 "below-to-above, object-detour는 다 좋아 이대로 승인해줘."
- `table-approach` `benchmark/cases/tabletop/table-approach/approval-20261222T1931-revise.yaml`: revise — 결정 2026-12-22T19:31, 기록 2026-12-22T19:31, 원문 "단 table-approach는 아예 빼거나 수정을 해야될 것 같아. 이건 그냥 간단한 이동에 불과해. 시작점을 테이블 좌측 아래쪽 예를 들어 바닥에 가까운 곳에서 시작을 해서 테이블에 있는 원기둥과 상자 사이 빈 공간에 내려오도록 하면 좋을 것 같아. 즉 시작점이 좀 더 어렵도록 해줘."
- `table-approach` `benchmark/cases/tabletop/table-approach/approval.yaml`: approved — 결정 2026-12-22T19:49, 기록 2026-12-22T19:49, 원문 "승인하고 다음 shelf 제작 진행해줘."

## 미해결 사항

- 없음
