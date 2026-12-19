# Contract: 세 변경의 내부 계약과 공개 계약 보존

이 계약은 공개 API를 더하지 않는다. 공개 동작의 정본은 `specs/001-core-foundation/contracts/core-api.md`,
`collision-policy.md`, `data-model.md`, `specs/002-benchmark-path-execution/contracts/replay-api.md`,
`replay-config-and-records.md`이며, 아래 내부 함수는 이 정본과 같은 결과를 내야 한다(`docs/requirements.md CON-005`).
밑줄로 시작하는 이름은 모두 모듈 내부용이다. `__all__`에 넣지 않는다.

## E05 — `collision.py`

| 항목 | 계약 |
| --- | --- |
| 대상 | `CollisionChecker._check_locked(q)`, 새 모듈 함수 `_pair_distance(pair, dist, fromto)` |
| 평가 | `self._pairs.checked` 순서로 모든 쌍에 `_geom_distance`를 한 번 부른다. 호출 수 = 검사 대상 쌍 수 |
| 결과 처리 | 비유한 거리 → 미완료 표시 후 다음 쌍. 유한 거리 → `min(dist, distance_report_max_m)`, `float`이 아니면 `_to_float(dist, "distance")`(생성자와 같은 오류), 최근접점 6개 중 비유한 값 → 미완료 표시 |
| 생성 | `_pair_distance`는 `_measure_locked`와 같은 인자로 `PairDistance` 생성자를 부른다. 최소 거리 쌍과 위반쌍에만 부른다 |
| 판정 | `collision-policy.md`의 상태 판정 규칙 그대로. 최소 거리 동률은 첫 쌍, 위반은 `≤ margin`, 미완료면 위반 `()` |
| 불변 | `distance()`·`_measure_locked()`·`check_interval()`·lock·검사 전용 `MjData`·반환 배열 읽기 전용 사본 |

## E06 — `transforms.py` 회전 검증

| 항목 | 계약 |
| --- | --- |
| 대상 | `_check_matrix`, `_check_rotation`, 모듈 상수 `_EYE3`(읽기 전용 3×3 단위 행렬) |
| 순서 | 실수 변환(`INVALID_INPUT`) → shape(`DIMENSION_MISMATCH`) → 유한성(`NON_FINITE`) → 직교성 → 행렬식. 직교성·행렬식 위반은 `INVALID_INPUT` "not a proper rotation matrix" |
| 직교성 | `MᵀM − I`의 모든 원소의 절댓값이 `_ROTATION_TOL` 이하(경계 포함). `np.allclose(MᵀM, I, rtol=0, atol=_ROTATION_TOL)`과 같은 판정이며 NaN은 거부 |
| 행렬식 | `abs(det(M) − 1) > _ROTATION_TOL`이면 거부(기존 그대로) |
| 허용차 | `_ROTATION_TOL = QUAT_NORM_TOL`(기존 정의 그대로) |

## E08-A — `transforms.py` Pose 오차와 `replay.py`

| 항목 | 계약 |
| --- | --- |
| `_hamilton(a, b)` | 검증 없는 Hamilton 곱 `a ⊗ b`의 네 성분. 성분 식과 연산 순서는 현재 `quat_multiply`의 식 그대로. 결과는 새 float64 `(4,)` 배열 |
| `quat_multiply(a, b)` | 공개. `check_vector`×2 → `_hamilton` → `_ro`. 결과·오류는 기존과 같음 |
| `_pose_error_values(pa, pb, qa, qb)` | 검증된 입력만 받는다. `rel = _hamilton(conj(qa), qb)`, `conj(q) = (w, −x, −y, −z)`(`x·−1.0`), 각도 `2·atan2(‖rel[1:]‖₂, |rel[0]|)`, 위치 `‖pa − pb‖₂`. 반환 `(float(위치), 각도)` |
| `pose_error(a, b)` | 공개. 기존 검사 네 개 → `_pose_error_values`. 결과·오류·반환 자료형은 기존과 비트 단위로 같음 |
| `_pose_error_poses(a, b)` | `type(a) is Pose and type(b) is Pose`가 아니면 `pose_error(a, b)`를 반환한다. 맞으면 a.position, b.position 유한성 → a.quaternion, b.quaternion 유한성과 `abs(norm − 1) ≤ QUAT_NORM_TOL` 순으로 확인하고, 위반이면 해당 공개 검사 함수(`check_vector`/`check_quaternion`)를 같은 `name`으로 불러 같은 오류를 낸다. 통과하면 `_pose_error_values` |
| 공개·내부 동등성 | 같은 입력에 대해 `_pose_error_poses`와 `pose_error`의 반환이 float64 비트 단위로 같거나, 같은 클래스·코드·필드·메시지의 오류. `tests/unit/test_pose_error_paths.py`가 확인(spec FR-013) |
| `replay.py` | `PathExecution._physics_tick()`의 `pose_error(ref_tcp, tcp)` 호출만 `_pose_error_poses(ref_tcp, tcp)`로 바꾼다. 두 FK 호출, step·시간표·기록은 그대로 |
| 입력 | 어느 함수도 입력 배열을 바꾸지 않는다 |

## 지켜야 할 공개 계약 목록 (spec FR-014)

공개 이름과 시그니처(`core/motionlab_core/__init__.py`, `transforms.__all__`), 자료형과 필드, `ErrorCode`와 오류 메시지,
재생 기록 파일과 열, 서비스·통신 메시지, `configs/` 파일 전체, `configs/validation/tolerances.yaml`의 값. 실행 C 마무리에서
`git diff 3dc47cc -- configs/ core/motionlab_core/contracts.py core/motionlab_core/errors.py core/motionlab_protocol/ visualization/`
가 비어 있는지 확인한다.
