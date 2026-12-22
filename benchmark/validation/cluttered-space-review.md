# 유형 검토 보고: 04 Cluttered Space (`cluttered-space`)

- 작성: 2026-12-22T09:59:02.164016+00:00, Git `8a38786481e9b438db3dc6b2bb032f4454bca3fa` (미커밋 변경 있음)
- 명령: `python -m motionlab_casegen type-report cluttered-space`
- 유형 기대 직접 판정(대표 사례): BLOCKED, 의도 위반: obstacle
- 목록: 공식 `catalog.yaml`, 검토 `review.yaml` (자산 위치 `benchmark`)
- 기준: specs/005-benchmark-case-generation/spec.md FR-033, data-model.md §TypeReview

## 실행 명령과 선택 순서

1. Core: `PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/review.yaml`
2. Viewer(Windows PowerShell): quickstart §4의 `run_viewer.py` 명령
3. [유형]에서 `Cluttered Space` 유형을 고른 뒤 사례를 아래 순서로 하나씩 [적용]하고, `reference`·`direct` 경로를 기구학·물리 두 모드로 실행한다.
   1. `case/cluttered-space/under-board-over-box` — 판 밑에서 기둥을 돌아 상자 너머로
   2. `case/cluttered-space/between-objects-around-post` — 물체 사이에서 기둥을 돌아 다른 물체 사이로

사례별 제작 명령(검증 기록의 실행 명령):

- `case/cluttered-space/under-board-over-box`: `python -m motionlab_casegen validate experiment/benchmark-generation/cluttered-space/under-board-over-box/candidate.yaml`
- `case/cluttered-space/between-objects-around-post`: `python -m motionlab_casegen validate experiment/benchmark-generation/cluttered-space/between-objects-around-post/candidate.yaml`

## 사례 요약

| 사례 | 목록 | 이름 | 관찰 의도 | 직접 연결(기대/실제) | 위반 범주 | 최종 경로 | 물리 | 승인 상태 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `under-board-over-box` | 공식 | 판 밑에서 기둥을 돌아 상자 너머로 | 낮은 채로 판 밑에서 팔을 당겨 빠져나와 기둥의 로봇 쪽을 돌고, 올라가며 다시 뻗어 상자를 넘은 뒤 내려감 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |
| `between-objects-around-post` | 공식 | 물체 사이에서 기둥을 돌아 다른 물체 사이로 | 물체 사이에서 위로 빠져나와 팔을 당겨 기둥의 로봇 쪽을 돌고, 다시 뻗어 반대편 물체 사이로 내려감 | BLOCKED / BLOCKED | obstacle | PASS | PASS | 승인 |

## 핵심 실측치

| 사례 | 위치 차이 (mm) | 방향 변화 (°) | 관절 경로 길이 (rad) | waypoint 수 | 우회량 (m) | 최소 거리 (m) | 형상쌍 | 관절 한계 여유 (°, 관절) | 참조 총시간 (s) | 물리 최종 관절 오차 (rad) | 탐색(방법·seed·경과 s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `under-board-over-box` | 1009.8 | 107.0 | 4.618 | 4 | 0.554 | 0.0260 | board – wrist_2_link/1 | 66.0 (J3) | 6.26 | 0.01369 | rrt_connect · 101 · 7.63 |
| `between-objects-around-post` | 928.3 | 108.5 | 4.205 | 5 | 0.459 | 0.0267 | box_g – wrist_2_link/0 | 71.2 (J3) | 6.26 | 0.01342 | rrt_connect · 101 · 5.76 |

## 사례 사이 차이 (spec FR-002)

| 사례 쌍 | 시작 TCP 위치 차 (mm) | 시작 방향 차 (°) | 목표 TCP 위치 차 (mm) | 목표 방향 차 (°) | 시작 관절 차 max (°) | 목표 관절 차 max (°) |
| --- | --- | --- | --- | --- | --- | --- |
| `under-board-over-box` ↔ `between-objects-around-post` | 155.8 | 1.8 | 56.0 | 0.3 | 28.7 | 8.8 |

## 참고한 외부 Benchmark

없음

## 사용자 결정 기록

결정은 `record-approval`로 사례 폴더의 `approval.yaml`에 원문·일시와 함께 남고, 이전 결정은 `approval-<기록 시각>-<결정>.yaml`로 보존된다.

- `between-objects-around-post` `benchmark/cases/cluttered-space/between-objects-around-post/approval.yaml`: approved — 결정 2026-12-22T18:58, 기록 2026-12-22T18:59, 원문 "모두 승인하고 다음 tabletop 제작 진행해줘."
- `clutter-to-clutter` `benchmark/cases/cluttered-space/clutter-to-clutter/approval.yaml`: replace — 결정 2026-12-22T16:57, 기록 2026-12-22T16:57, 원문 "세 사례 모두 팔을 한 번 들었다 내리면 끝나서 Single Obstacle과 구별되지 않아. 장애물이 한 덩어리처럼 붙어 있거나, 경로에 영향을 주지 않는 장식용 물체도 있어."
- `different-route` `benchmark/cases/cluttered-space/different-route/approval.yaml`: replace — 결정 2026-12-22T16:57, 기록 2026-12-22T16:57, 원문 "세 사례 모두 팔을 한 번 들었다 내리면 끝나서 Single Obstacle과 구별되지 않아. 장애물이 한 덩어리처럼 붙어 있거나, 경로에 영향을 주지 않는 장식용 물체도 있어."
- `multi-obstacle-detour` `benchmark/cases/cluttered-space/multi-obstacle-detour/approval.yaml`: replace — 결정 2026-12-22T16:57, 기록 2026-12-22T16:57, 원문 "세 사례 모두 팔을 한 번 들었다 내리면 끝나서 Single Obstacle과 구별되지 않아. 장애물이 한 덩어리처럼 붙어 있거나, 경로에 영향을 주지 않는 장식용 물체도 있어."
- `under-board-over-box` `benchmark/cases/cluttered-space/under-board-over-box/approval.yaml`: approved — 결정 2026-12-22T18:58, 기록 2026-12-22T18:58, 원문 "모두 승인하고 다음 tabletop 제작 진행해줘."

## 미해결 사항

- 없음
