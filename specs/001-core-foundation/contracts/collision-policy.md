# Contract: 충돌·유효 판정 정책

**Status**: 확정(1단계) | 정책 버전 `collision-policy/1` | 근거: [spec.md](../spec.md) Clarifications, [research.md](../research.md) R4–R6, R14

이 문서는 `docs/architecture.md §위험과 미결정`의 **충돌·유효 판정** 계약을 1단계에서 확정한 정의다. 2단계 Benchmark 재검증은
이 정책을 그대로 쓴다(`docs/decisions.md DEC-004`). 값은 `configs/collision/default.yaml` 한 곳에 있다.

## 판정 대상 형상쌍

판정 대상은 **로봇 링크 충돌 형상**(shoulder_link ~ wrist_3_link의 원본 충돌 형상)과 다음 상대의 모든 조합이다.

| 범주 | 상대 |
| --- | --- |
| `self` | 다른 로봇 링크의 충돌 형상 |
| `base` | 베이스 원통 `pose_base_proxy` |
| `floor` | 바닥 plane |
| `obstacle` | 장면의 정적 장애물 |

로봇 링크가 끼지 않는 쌍(장애물–장애물, 장애물–베이스 원통, 장애물–바닥, 베이스 원통–바닥)은 장면 구성의 문제이며 로봇 상태와 무관하므로 판정 대상이 아니다. 정적 장애물이 서로 겹치거나 베이스 원통과 겹쳐도 장면은 불러온다.

허용 접촉(판정 대상에서 제외)은 다음 세 가지뿐이다(spec FR-021).

1. 관절로 직접 이어진 인접 링크 쌍: base–shoulder, shoulder–upper_arm, upper_arm–forearm, forearm–wrist_1, wrist_1–wrist_2, wrist_2–wrist_3. base 쪽 형상인 베이스 원통–shoulder_link도 여기에 속한다.
2. 베이스 원통과 base 링크(원본 base 링크에는 충돌 형상이 없어 현재 해당 쌍은 없다).
3. 베이스 원통·base 링크와 바닥.

물리 시뮬레이션도 같은 허용 접촉을 따른다. 합성 장면에 base–shoulder_link 접촉 제외를 추가하고, 나머지 인접 쌍은 MuJoCo parent 필터가 제외한다.

## 단일 상태 판정

1. 관절 상태 입력을 검증한다(길이 6, 유한값, 관절 한계). 위반은 `CoreError`이며 판정 결과가 아니다.
2. 판정 전용 데이터에서 기구학을 계산하고, 판정 대상 쌍마다 거리 `d`를 구한다(상한 `distance_report_max`).
3. `d`가 비유한 값인 쌍이 있으면 `INCOMPLETE`(`NON_FINITE_DISTANCE`).
4. `d ≤ margin`인 쌍이 하나라도 있으면 `INVALID`, 그 쌍들을 `violations`로 보고한다. 아니면 `VALID`.
5. 결과에는 최소 거리 쌍과 적용 정책(margin, 정책 버전)을 항상 담는다.

경계: `d = margin`은 무효다. margin = 0이면 맞닿음(`d = 0`)과 침투(`d < 0`)만 무효다.

## 관절 구간 판정

| 항목 | 규칙 |
| --- | --- |
| 보간 | 관절 공간 선형 `q(s) = q0 + s (q1 − q0)`, `s ∈ [0, 1]` |
| 표본 수 | `n = max(1, ceil(max_j |q1_j − q0_j| / max_joint_step))`, 표본 `s_k = k / n`, `k = 0..n` (양 끝점 포함) |
| 길이 0 | `q0 = q1`이면 표본 1개(단일 상태 판정과 같은 결과) |
| 순서 | `k = 0`부터 차례로 검사하고 처음 `INVALID`인 표본에서 멈춘다 |
| 미완료 | `n + 1 > max_samples`면 검사하지 않고 `INCOMPLETE`(`SAMPLE_LIMIT_EXCEEDED`). 표본 판정이 `INCOMPLETE`면 구간도 `INCOMPLETE` |
| 유효 범위 | `VALID`는 기록된 정책과 검사한 표본에 한정한다. 표본 사이 연속 구간의 무충돌을 보장하지 않는다(`docs/requirements.md CON-003`) |

## 설정 값 (`configs/collision/default.yaml`)

| 키 | 값 | 출처 |
| --- | --- | --- |
| `margin_m` | `0.002` | research R14, 2026-12-13 사용자 선택 |
| `max_joint_step_rad` | `0.005` | research R14, 2026-12-13 사용자 선택 |
| `max_samples` | `10000` | research R14 |
| `distance_report_max_m` | `1.0` | research R14 |

## 재현

같은 모델 ID·장면 ID·정책 값·입력이면 같은 결과가 나온다. 결과의 `policy` 필드만으로 판정 조건을 재구성할 수 있다.
