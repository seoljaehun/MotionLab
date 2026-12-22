# 유형 검토 보고: 09 Self Collision (`self-collision`)

- 작성: 2026-12-22T14:08:30.815614+00:00, Git `a8fb2283feaec76fdf9848f0e61c2956ece4bb20` (미커밋 변경 있음)
- 명령: `python -m motionlab_casegen type-report self-collision`
- 유형 기대 직접 판정(대표 사례): BLOCKED, 의도 위반: self
- 목록: 공식 `catalog.yaml`, 검토 `review.yaml` (자산 위치 `benchmark`)
- 기준: specs/005-benchmark-case-generation/spec.md FR-033, data-model.md §TypeReview

## 실행 명령과 선택 순서

1. Core: `PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/review.yaml`
2. Viewer(Windows PowerShell): quickstart §4의 `run_viewer.py` 명령
3. [유형]에서 `Self Collision` 유형을 고른 뒤 사례를 아래 순서로 하나씩 [적용]하고, `reference`·`direct` 경로를 기구학·물리 두 모드로 실행한다.
   1. `case/self-collision/fold-to-unfold` — 접힌 팔 펴기
   2. `case/self-collision/posture-transition` — 팔을 반대편으로 넘기며 손 뒤집기
   3. `case/self-collision/different-link-interaction` — 접힌 채로 손을 위팔 너머로 옮기기

사례별 제작 명령(검증 기록의 실행 명령):

- `case/self-collision/fold-to-unfold`: `python -m motionlab_casegen validate experiment/benchmark-generation/self-collision/fold-to-unfold/candidate.yaml`
- `case/self-collision/posture-transition`: `python -m motionlab_casegen validate experiment/benchmark-generation/self-collision/posture-transition/candidate.yaml`
- `case/self-collision/different-link-interaction`: `python -m motionlab_casegen validate experiment/benchmark-generation/self-collision/different-link-interaction/candidate.yaml`

## 사례 요약

| 사례 | 목록 | 이름 | 관찰 의도 | 직접 연결(기대/실제) | 위반 범주 | 최종 경로 | 물리 | 승인 상태 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `fold-to-unfold` | 공식 | 접힌 팔 펴기 | 접힌 팔꿈치를 먼저 열어 아래팔을 세우면서 손을 아래팔에서 떼고, 이어서 팔을 바깥으로 뻗으며 손 방향을 맞춤 | BLOCKED / BLOCKED | self | PASS | PASS | 승인 |
| `posture-transition` | 공식 | 팔을 반대편으로 넘기며 손 뒤집기 | 누운 팔을 위로 들어 반대편으로 넘기면서 손을 아래팔에서 떼어 놓고, 넘어간 뒤 손을 돌려 목표 자세로 맞춤 | BLOCKED / BLOCKED | self | PASS | PASS | 승인 |
| `different-link-interaction` | 공식 | 접힌 채로 손을 위팔 너머로 옮기기 | 팔꿈치를 조금 열어 손과 위팔 사이를 벌리고, 손목을 돌려 위팔을 지나보낸 뒤 다시 접으며 손을 아래로 내림 | BLOCKED / BLOCKED | self | PASS | PASS | 승인 |

기대 직접 판정과 근거(직접 연결 실행 전에 고정, spec FR-006):

- `fold-to-unfold`: BLOCKED — 팔꿈치와 손목이 동시에 돌면 팔이 펴지는 도중에 손끝 링크가 아래팔 안쪽을 지나간다
- `posture-transition`: BLOCKED — 팔이 넘어가는 동안 손목이 함께 뒤집히면서 손끝 링크가 아래팔을 지나간다
- `different-link-interaction`: BLOCKED — 팔이 접힌 상태에서 손목이 크게 돌면 손목 링크가 위팔을 지나간다. 다른 두 사례는 아래팔, 이 사례는 위팔과 부딪힌다

## 핵심 실측치

| 사례 | 위치 차이 (mm) | 방향 변화 (°) | 관절 경로 길이 (rad) | waypoint 수 | 우회량 (m) | 최소 거리 (m) | 형상쌍 | 관절 한계 여유 (°, 관절) | 참조 총시간 (s) | 물리 최종 관절 오차 (rad) | 탐색(방법·seed·경과 s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `fold-to-unfold` | 787.7 | 123.6 | 4.380 | 3 | 0.199 | 0.0200 | wrist_1_link/0 – wrist_3_link/0 | 35.7 (J3) | 6.31 | 0.02245 | rrt_connect · 101 · 6.09 |
| `posture-transition` | 1173.0 | 177.3 | 5.569 | 3 | 0.382 | 0.0200 | wrist_1_link/0 – wrist_3_link/0 | 114.8 (J5) | 10.00 | 0.01587 | rrt_connect · 101 · 7.43 |
| `different-link-interaction` | 558.7 | 163.1 | 5.439 | 3 | 0.296 | 0.0223 | upper_arm_link/0 – wrist_3_link/0 | 20.6 (J3) | 8.41 | 0.00850 | rrt_connect · 101 · 6.15 |

## 사례 사이 차이 (spec FR-002)

| 사례 쌍 | 시작 TCP 위치 차 (mm) | 시작 방향 차 (°) | 목표 TCP 위치 차 (mm) | 목표 방향 차 (°) | 시작 관절 차 max (°) | 목표 관절 차 max (°) |
| --- | --- | --- | --- | --- | --- | --- |
| `fold-to-unfold` ↔ `posture-transition` | 656.5 | 165.7 | 1331.6 | 116.2 | 212.8 | 125.4 |
| `fold-to-unfold` ↔ `different-link-interaction` | 120.4 | 149.7 | 719.6 | 145.6 | 215.1 | 113.3 |
| `posture-transition` ↔ `different-link-interaction` | 744.9 | 129.9 | 846.9 | 169.1 | 228.3 | 127.2 |

## 참고한 외부 Benchmark

없음

## 사용자 결정 기록

결정은 `record-approval`로 사례 폴더의 `approval.yaml`에 원문·일시와 함께 남고, 이전 결정은 `approval-<기록 시각>-<결정>.yaml`로 보존된다.

- `different-link-interaction` `benchmark/cases/self-collision/different-link-interaction/approval.yaml`: approved — 결정 2026-12-22T23:08, 기록 2026-12-22T23:08, 원문 "승인하고 다음 ground 제작 진행해줘."
- `fold-to-unfold` `benchmark/cases/self-collision/fold-to-unfold/approval.yaml`: approved — 결정 2026-12-22T23:08, 기록 2026-12-22T23:08, 원문 "승인하고 다음 ground 제작 진행해줘."
- `posture-transition` `benchmark/cases/self-collision/posture-transition/approval.yaml`: approved — 결정 2026-12-22T23:08, 기록 2026-12-22T23:08, 원문 "승인하고 다음 ground 제작 진행해줘."

## 미해결 사항

- 없음
