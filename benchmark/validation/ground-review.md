# 유형 검토 보고: 10 Ground (`ground`)

- 작성: 2026-12-22T14:50:21.469874+00:00, Git `27243efd593d47d3e9546bef2db20778fca66e09` (미커밋 변경 있음)
- 명령: `python -m motionlab_casegen type-report ground`
- 유형 기대 직접 판정(대표 사례): BLOCKED, 의도 위반: floor
- 목록: 공식 `catalog.yaml`, 검토 `review.yaml` (자산 위치 `benchmark`)
- 기준: specs/005-benchmark-case-generation/spec.md FR-033, data-model.md §TypeReview

## 실행 명령과 선택 순서

1. Core: `PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/review.yaml`
2. Viewer(Windows PowerShell): quickstart §4의 `run_viewer.py` 명령
3. [유형]에서 `Ground` 유형을 고른 뒤 사례를 아래 순서로 하나씩 [적용]하고, `reference`·`direct` 경로를 기구학·물리 두 모드로 실행한다.
   1. `case/ground/low-to-high` — 바닥 근처에서 위로
   2. `case/ground/ground-avoidance` — 바닥을 피해 반대편으로
   3. `case/ground/low-reach-transition` — 바닥 가까이에서 멀리 뻗기

사례별 제작 명령(검증 기록의 실행 명령):

- `case/ground/low-to-high`: `python -m motionlab_casegen validate experiment/benchmark-generation/ground/low-to-high/candidate.yaml`
- `case/ground/ground-avoidance`: `python -m motionlab_casegen validate experiment/benchmark-generation/ground/ground-avoidance/candidate.yaml`
- `case/ground/low-reach-transition`: `python -m motionlab_casegen validate experiment/benchmark-generation/ground/low-reach-transition/candidate.yaml`

## 사례 요약

| 사례 | 목록 | 이름 | 관찰 의도 | 직접 연결(기대/실제) | 위반 범주 | 최종 경로 | 물리 | 승인 상태 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `low-to-high` | 공식 | 바닥 근처에서 위로 | 팔꿈치를 열며 손을 바닥 위로 낮게 빼낸 뒤, 팔을 펴면서 손을 위로 높이 들어 올림 | BLOCKED / BLOCKED | floor | PASS | PASS | 승인 |
| `ground-avoidance` | 공식 | 바닥을 피해 반대편으로 | 뻗은 팔을 들어 올리며 반대편으로 돌고, 도착한 쪽에서 손을 바닥 가까이 내림 | BLOCKED / BLOCKED | floor | PASS | PASS | 승인 |
| `low-reach-transition` | 공식 | 바닥 가까이에서 멀리 뻗기 | 접힌 팔을 펴며 손을 바닥 위로 낮게 앞으로 내보내고, 손을 앞으로 돌리면서 목표점까지 그대로 뻗음 | BLOCKED / BLOCKED | floor | PASS | PASS | 승인 |

기대 직접 판정과 근거(직접 연결 실행 전에 고정, spec FR-006):

- `low-to-high`: BLOCKED — 손이 바닥 바로 위에 있을 때 손목이 함께 돌면 손끝 링크가 바닥 아래로 내려간다
- `ground-avoidance`: BLOCKED — 시작과 목표가 모두 바닥 근처라서 팔이 돌며 접히는 동안 손끝 링크가 바닥 아래로 내려간다
- `low-reach-transition`: BLOCKED — 손을 낮게 둔 채 팔을 펴면서 손목이 돌면 손끝 링크가 바닥 아래로 내려간다

## 핵심 실측치

| 사례 | 위치 차이 (mm) | 방향 변화 (°) | 관절 경로 길이 (rad) | waypoint 수 | 우회량 (m) | 최소 거리 (m) | 형상쌍 | 관절 한계 여유 (°, 관절) | 참조 총시간 (s) | 물리 최종 관절 오차 (rad) | 탐색(방법·seed·경과 s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `low-to-high` | 868.5 | 153.7 | 8.287 | 3 | 0.367 | 0.0204 | floor – wrist_3_link/0 | 25.3 (J3) | 14.32 | 0.01598 | rrt_connect · 101 · 5.64 |
| `ground-avoidance` | 1206.9 | 123.7 | 5.510 | 3 | 1.059 | 0.0292 | floor – wrist_3_link/0 | 45.2 (J3) | 7.57 | 0.01400 | rrt_connect · 101 · 5.00 |
| `low-reach-transition` | 531.3 | 130.1 | 4.394 | 3 | 0.032 | 0.0234 | floor – wrist_3_link/0 | 34.0 (J3) | 6.76 | 0.02593 | rrt_connect · 101 · 2.28 |

## 사례 사이 차이 (spec FR-002)

| 사례 쌍 | 시작 TCP 위치 차 (mm) | 시작 방향 차 (°) | 목표 TCP 위치 차 (mm) | 목표 방향 차 (°) | 시작 관절 차 max (°) | 목표 관절 차 max (°) |
| --- | --- | --- | --- | --- | --- | --- |
| `low-to-high` ↔ `ground-avoidance` | 1058.8 | 148.4 | 857.9 | 167.3 | 215.0 | 400.2 |
| `low-to-high` ↔ `low-reach-transition` | 593.7 | 119.6 | 1251.8 | 113.0 | 115.0 | 207.5 |
| `ground-avoidance` ↔ `low-reach-transition` | 824.9 | 137.8 | 887.8 | 129.6 | 174.7 | 264.8 |

## 참고한 외부 Benchmark

없음

## 사용자 결정 기록

결정은 `record-approval`로 사례 폴더의 `approval.yaml`에 원문·일시와 함께 남고, 이전 결정은 `approval-<기록 시각>-<결정>.yaml`로 보존된다.

- `ground-avoidance` `benchmark/cases/ground/ground-avoidance/approval.yaml`: approved — 결정 2026-12-22T23:36, 기록 2026-12-22T23:36, 원문 "low-to-high, ground-avoidance는 양호해서 승인할게."
- `low-reach-transition` `benchmark/cases/ground/low-reach-transition/approval-20261222T2336-revise.yaml`: revise — 결정 2026-12-22T23:36, 기록 2026-12-22T23:36, 원문 "대신 low-reach-transition는 수정이 필요해 보여. 경로를 따라가는 과정에서 마지막쯤에 목표점보다 과도하게 쓸데없이 위로 많이 올라가는 것 같은데, 내가 눈으로 봤을 때는 굳이 그렇게 올라가지 않고 바로 목표점으로 갈 수 있어보였어."
- `low-reach-transition` `benchmark/cases/ground/low-reach-transition/approval.yaml`: approved — 결정 2026-12-22T23:50, 기록 2026-12-22T23:50, 원문 "승인."
- `low-to-high` `benchmark/cases/ground/low-to-high/approval.yaml`: approved — 결정 2026-12-22T23:36, 기록 2026-12-22T23:36, 원문 "low-to-high, ground-avoidance는 양호해서 승인할게."

## 미해결 사항

- 없음
