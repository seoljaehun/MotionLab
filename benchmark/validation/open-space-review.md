# 유형 검토 보고: 01 Open Space (`open-space`)

- 작성: 2026-12-22T07:03:05.257944+00:00, Git `16f7d43b4f011fa6a280af805cc5e6d2399317f4` (미커밋 변경 있음)
- 명령: `python -m motionlab_casegen type-report open-space`
- 유형 기대 직접 판정(대표 사례): VALID, 의도 위반: 없음
- 목록: 공식 `catalog.yaml`, 검토 `review.yaml` (자산 위치 `benchmark`)
- 기준: specs/005-benchmark-case-generation/spec.md FR-033, data-model.md §TypeReview

## 실행 명령과 선택 순서

1. Core: `PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/review.yaml`
2. Viewer(Windows PowerShell): quickstart §4의 `run_viewer.py` 명령
3. [유형]에서 `Open Space` 유형을 고른 뒤 사례를 아래 순서로 하나씩 [적용]하고, `reference`·`direct` 경로를 기구학·물리 두 모드로 실행한다.
   1. `case/open-space/short-move` — 짧은 이동
   2. `case/open-space/long-move` — 긴 이동
   3. `case/open-space/large-pose-change` — 큰 자세 변화

사례별 제작 명령(검증 기록의 실행 명령):

- `case/open-space/short-move`: `python -m motionlab_casegen validate experiment/benchmark-generation/open-space/short-move/candidate.yaml`
- `case/open-space/long-move`: `python -m motionlab_casegen validate experiment/benchmark-generation/open-space/long-move/candidate.yaml`
- `case/open-space/large-pose-change`: `python -m motionlab_casegen validate experiment/benchmark-generation/open-space/large-pose-change/candidate.yaml`

## 사례 요약

| 사례 | 목록 | 이름 | 관찰 의도 | 직접 연결(기대/실제) | 위반 범주 | 최종 경로 | 물리 | 승인 상태 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `short-move` | 공식 | 짧은 이동 | TCP가 같은 높이와 방향으로 옆으로 0.30 m 이동 | VALID / VALID | — | PASS | PASS | 승인 |
| `long-move` | 공식 | 긴 이동 | TCP가 높이 0.20 m에서 0.65 m로 오르며 앞쪽을 크게 돌아 약 1.15 m 떨어진 반대쪽으로 이동 | VALID / VALID | — | PASS | PASS | 승인 |
| `large-pose-change` | 공식 | 큰 자세 변화 | 여섯 관절이 모두 약 39~75° 움직이며 공구가 바라보는 방향이 아래에서 옆(수평)으로 90° 바뀜 | VALID / VALID | — | PASS | PASS | 승인 |

## 핵심 실측치

| 사례 | 위치 차이 (mm) | 방향 변화 (°) | 관절 경로 길이 (rad) | waypoint 수 | 우회량 (m) | 최소 거리 (m) | 형상쌍 | 관절 한계 여유 (°, 관절) | 참조 총시간 (s) | 물리 최종 관절 오차 (rad) | 탐색(방법·seed·경과 s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `short-move` | 300.0 | 0.0 | 0.910 | 2 | 0.005 | 0.0394 | pose_base_proxy – upper_arm_link/1 | 62.8 (J3) | 1.29 | 0.00762 | 직접 연결 채택 |
| `long-move` | 1146.7 | 0.0 | 3.393 | 2 | 0.302 | 0.0394 | pose_base_proxy – upper_arm_link/1 | 76.8 (J3) | 4.21 | 0.01416 | 직접 연결 채택 |
| `large-pose-change` | 582.6 | 179.7 | 2.534 | 2 | 0.100 | 0.0394 | pose_base_proxy – upper_arm_link/1 | 58.3 (J3) | 2.62 | 0.02246 | 직접 연결 채택 |

## 사례 사이 차이 (spec FR-002)

| 사례 쌍 | 시작 TCP 위치 차 (mm) | 시작 방향 차 (°) | 목표 TCP 위치 차 (mm) | 목표 방향 차 (°) | 시작 관절 차 max (°) | 목표 관절 차 max (°) |
| --- | --- | --- | --- | --- | --- | --- |
| `short-move` ↔ `long-move` | 734.9 | 0.0 | 745.0 | 0.0 | 80.4 | 77.3 |
| `short-move` ↔ `large-pose-change` | 468.4 | 0.0 | 417.6 | 179.7 | 54.4 | 83.6 |
| `long-move` ↔ `large-pose-change` | 292.2 | 0.0 | 633.9 | 179.7 | 26.0 | 155.6 |

## 참고한 외부 Benchmark

없음

## 사용자 결정 기록

결정은 `record-approval`로 사례 폴더의 `approval.yaml`에 원문·일시와 함께 남고, 이전 결정은 `approval-<기록 시각>-<결정>.yaml`로 보존된다.

- `large-pose-change` `benchmark/cases/open-space/large-pose-change/approval-20261222T1501-approved.yaml`: approved — 결정 2026-12-22T15:01, 기록 2026-12-22T15:01, 원문 "세 사례 모두 승인"
- `large-pose-change` `benchmark/cases/open-space/large-pose-change/approval-20261222T1547-revise.yaml`: revise — 결정 2026-12-22T15:47, 기록 2026-12-22T15:47, 원문 "barrier로 넘어가기 전에 open space의 큰 자세 변화에서 매니퓰레이터의 시작점이 좀더 바닥과 가까웠으면 좋겠어. 큰 자세변화인데, 시작점과 도착점 사이가 너무 가까워서 큰 자세 변화가 잘 안보이는 것 같아. 나머지는 다 이대로 유지하고 open에서 3번째 큰 자세 변화만 수정해줘."
- `large-pose-change` `benchmark/cases/open-space/large-pose-change/approval-20261222T1556-revise.yaml`: revise — 결정 2026-12-22T15:56, 기록 2026-12-22T15:56, 원문 "전보다 더 안좋아졌어. 확실히 전보다는 눈으로 봤을 때 큰 자세 변화가 일어났는데, 지금 만든건 그냥 긴거리 이동이랑 다를바 없어. 큰 자세 변화라는건 매니퓰레이터의 모든 관절에서 적절한 변화가 다 일어나야되는데, 지금 만든건 중간 관절만 큰 변화가 일어나잖아. 특히 도착점에서 매니퓰레이터의 끝 관절이 바라보는 방향이 좀 달라졌으면 좋겠어. 전체적으로 모든 관절의 변화가 있으면서 매니퓰레이터의 엔드이펙터 부분이 바라보는 방향이 달라지면 좋을 것 같아. 긴거리 이동이랑 구분이 되어야돼. 이거에 맞게 수정해줘."
- `large-pose-change` `benchmark/cases/open-space/large-pose-change/approval.yaml`: approved — 결정 2026-12-22T16:03, 기록 2026-12-22T16:03, 원문 "승인. barrier로 넘어가줘"
- `long-move` `benchmark/cases/open-space/long-move/approval.yaml`: approved — 결정 2026-12-22T15:01, 기록 2026-12-22T15:01, 원문 "세 사례 모두 승인"
- `short-move` `benchmark/cases/open-space/short-move/approval.yaml`: approved — 결정 2026-12-22T15:01, 기록 2026-12-22T15:01, 원문 "세 사례 모두 승인"

## 미해결 사항

- 없음
