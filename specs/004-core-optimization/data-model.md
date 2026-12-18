# Data Model — 004-core-optimization

이 기능은 공개 자료형을 더하거나 바꾸지 않는다. `Pose`, `PairDistance`, `StateCheckResult`, `IntervalCheckResult`, 재생 결과와
기록은 `specs/001-core-foundation/data-model.md`, `specs/002-benchmark-path-execution/data-model.md`와
`core/motionlab_core/contracts.py`를 그대로 따른다. 아래는 내부 구현과 검증 도구가 쓰는 엔티티다.

## 1. 내부 집계 후보 (E05, 공개하지 않음)

`CollisionChecker._check_locked()` 한 번의 호출 안에서만 존재한다.

| 필드 | 뜻 | 규칙 |
| --- | --- | --- |
| `pair` | 검사 대상 형상쌍(`GeomPair`) | `self._pairs.checked`의 순회 순서 |
| `distance` | 절단·`float` 변환을 마친 거리(m) | 유한값만 후보가 된다 |
| `fromto` | 그 쌍의 최근접점 배열 `(6,)` float64 | 쌍마다 새로 만든다(재사용 없음). 모든 원소가 유한해야 후보가 된다 |

- **최소 거리 후보**: `distance < 현재 최소`일 때만 바뀐다(동률이면 먼저 나온 쌍 유지).
- **위반 후보 목록**: `distance ≤ margin`인 후보를 순회 순서대로 모은다.
- **결과 생성**: 최소 거리 후보와 위반 후보에만 `PairDistance`를 만든다. 같은 후보면 한 객체를 공유한다. 비유한 쌍이 하나라도
  있으면 판정은 `INCOMPLETE`(`NON_FINITE_DISTANCE`), 위반은 빈 튜플, 최소 거리는 유효 후보 중 최소(없으면 `None`).

## 2. Pose 오차 계산 경로 (E08-A)

| 경로 | 입력 | 검사 | 계산 |
| --- | --- | --- | --- |
| 공개 `pose_error(a, b)` | 지원하는 모든 입력 | 위치 `check_vector`×2, Quaternion `check_quaternion`×2 | `_pose_error_values` |
| 내부 `_pose_error_poses(a, b)` | 정확한 `Pose` 두 개 | 위치·Quaternion 유한성, Quaternion 단위 norm(위반 시 공개 검사 함수 호출) | `_pose_error_values` |
| 내부, `Pose`가 아닌 입력 | 그 밖 | 공개 경로에 위임 | 공개 경로 |

반환은 `(위치 오차 m, 방향 오차 rad)`의 Python `float` 두 개이며 공개·내부가 비트 단위로 같다. 세부 계약은
[contracts/internal-equivalence.md](contracts/internal-equivalence.md).

## 3. 비교 측정 엔티티 (검증 도구)

### 3.1 Variant

| 필드 | 뜻 |
| --- | --- |
| `name` | `base` 또는 `candidate` |
| `commit` | 사본을 만든 커밋 해시(base `3dc47cc…`, 후보는 실행 C의 반영 커밋) |
| `tree_digest` | 사본의 `core/`·`configs/` 파일 SHA-256 목록의 해시 |
| `python`, `env` | 인터프리터 경로·버전, MuJoCo·NumPy·SciPy 버전 |

### 3.2 Condition

`contracts/perf-comparison.md §조건`의 11개. 필드: `id`(예: `W-K-CYL`), `boundary`(Warm/Cold), `mode`(kinematic/physics),
`path_file`, `config_hash`, `expected_samples` 또는 `expected_steps`, `representative`(bool).

### 3.3 Pair

| 필드 | 뜻 |
| --- | --- |
| `batch_id`, `condition_id`, `pair_index` | 식별자 |
| `order` | `AB`(홀수) 또는 `BA`(짝수) |
| `base`, `candidate` | 각 실행의 `elapsed_ns`, `cpu_user_s`, `cpu_system_s`, `rss_kb`(Warm은 요청 직후 워커 RSS, Cold는 자식 peak), `exit_code`, `verdict`, `samples` 또는 `steps`, `result_digest` |
| `valid` | 양쪽 모두 유효한가 |
| `invalid_reason` | 무효 사유(무효면 양쪽을 함께 제외) |

`result_digest`는 [기능 결과 정규화](contracts/perf-comparison.md#기능-결과-정규화) 뒤의 SHA-256이다. 두 쪽이 다르면 그 쌍은 기능
불일치로 보고하고 성능 집계와 별개로 실패 처리한다.

### 3.4 Batch summary

조건별 `n_valid`, base·후보 p50/p95, 절감 ms, 개선율, 속도비, p95 변화율, 대응쌍 차이 중앙값·IQR, 각 지표의 95% bootstrap CI,
CPU p50 증가율, 진단용 Warm 조건·비교군별 RSS `early`(측정 요청 1–10번째 p50)·`late`(31–40번째 p50)·증가율, 준비 직후·`malloc_trim(0)` 전후 RSS, 관문별 통과 여부(p50·p95·CPU), 무효·보충 기록. 배치 단위로 독립 판정한다.

### 3.4a Memory batch summary

메모리 배치(2026-12-18 사용자 결정): Warm 7조건·비교군별 `trim_rss(n)`(n = 25, 50, …, 300, `malloc_trim(0)` 직후 RSS, KiB)와
trim 직전 RSS, `trim_rss(300) − trim_rss(50)`, 관문 (1) 후보 증가량 ≤ base 증가량 + 5 MB, (2) 후보 `trim_rss(300)` ≤ base × 1.05,
요청별 기능 결과 대조 결과. 미달하면 기준을 더 바꾸지 않고 최종 판정은 `FAIL`이다.

메모리 재판정 배치(2026-12-19 사용자 결정, 위 메모리 배치 판정을 대체): Warm 7조건·비교군별 워커 3개의 `in_use(n)`(n = 0, 50, …, 300, KiB), trim 뒤 RSS(진단), CPython 블록·gc 객체 수(진단), 워커 3개 중앙값의 `in_use(300) − in_use(50)`과 `in_use(300)`, 관문 (1)·(2) 결과. 미달하면 기준을 더 바꾸지 않고 최종 판정은 `FAIL`이다. 통과하면 `PASS` 조건의 "메모리 배치"는 이 배치를 가리킨다.

### 3.5 Final verdict

| 값 | 조건 |
| --- | --- |
| `PASS` | 본 배치와 독립 재확인이 모두 spec FR-022 지연·CPU 관문을 충족하고, 메모리 배치가 메모리 관문을 충족하고, 기능 불일치·원인 미확인 회귀가 없음 |
| `HOLD` | 배치 결과가 상충하거나, 원인 미확인 지연·자원 문제, 미완료 필수 검증이 남음 |
| `FAIL` | 관문 미달이 재현되거나 기능 불일치가 있음 |

조건이 여럿 겹치면 `FAIL` > `HOLD` > `PASS` 순으로 앞의 값을 쓴다. 예: 한 배치만 관문에 미달하고 다른 배치·대상 재확인이 통과하면
상충이므로 `HOLD`, 두 배치 모두 같은 관문에 미달하면 `FAIL`. `HOLD`와 `FAIL`은 기능 완료로 보지 않는다(spec FR-023).
