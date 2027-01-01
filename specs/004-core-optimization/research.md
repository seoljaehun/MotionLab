# Research — 004-core-optimization

> 이 문서가 가리키는 로컬 `experiment/core-optimization/` 자료는 2027-01-01에 지웠다. 결론은 [preliminary-experiments.md](validation/preliminary-experiments.md)에 있다.

각 항목은 Decision / Rationale / Alternatives considered 형식이다. 근거 자료는 `kickoff/core-optimization.md`와 로컬 E11 자료
(`experiment/core-optimization/e11-integration-validation/`, Git 미추적)다. E11 값은 근거일 뿐 이 기능의 합격 증거가 아니다
(`.specify/memory/constitution.md` VIII).

## R1. 기준 소스와 반영 방식

- **Decision**: 비교 기준(base)은 `main`의 `3dc47cc`다. 이 커밋의 `core/`·`configs/`·`tests/`·`benchmark/`·`visualization/`은
  E11 기준 `fccf01c`와 같다(2026-12-18 `git diff --stat fccf01c 3dc47cc` 확인). E05·E06은 E11 개별 패치
  (`e05-results-only.patch`, `e06-rotation-check.patch`)를 해시 확인 뒤 `git apply -p2`로 반영한다. E08-A는 clarify 결정
  (계산식 공유)에 따라 E11 패치를 쓰지 않고 R3 설계로 새로 구현한다.
- **Rationale**: E05·E06은 E11에서 비트 단위 동등성과 성능이 검증된 코드 그대로가 가장 작은 변경이다. 통합 패치는 E08-A를
  포함하므로 그대로 쓸 수 없고, 개별 패치를 쓰면 E06·E08-A의 `transforms.py` 줄 이동 문제도 없다.
- **Alternatives considered**: (a) 통합 패치 적용 후 E08-A 부분만 고침 — 되돌리는 diff가 생겨 검토가 어렵다. (b) 세 변경을
  모두 손으로 다시 작성 — 검증된 코드와 달라질 위험만 커진다.
- **확인 값**: 개별 패치 SHA-256은 `patches/manifest.json`의 값(E05 `e2be9fad…c4cc4`, E06 `e6f05778…e8a7a`)과 같아야 하고,
  통합 패치는 `789270ed…7243`이다. 적용 전 `git apply --check -p2`로 확인한다.
- **근거 파일 의존**: E05·E06 패치 파일은 Git 미추적인 로컬 `experiment/`에만 있다. 실행 C 시점에 파일이 없거나 해시가 다르면
  멈추고 보고한다(손으로 다시 쓰지 않는다). 반영 뒤에는 공식 코드와 `validation/preflight.md`의 해시 기록이 근거가 되므로
  `experiment/`가 없는 환경에서도 이후 검증(Phase 6–7)은 진행할 수 있다.

## R2. E05 반영 범위

- **Decision**: E05 패치를 그대로 반영한다. `_check_locked()`은 쌍마다 거리를 한 번 재고 거리 변환·절단·유한성·최근접점
  검사를 모두 한 뒤 최소 거리 후보와 위반 후보만 모아, 반환할 쌍에만 `PairDistance`를 만든다. 시험이 바꿔 끼우는
  `_geom_distance` 경로를 그대로 쓴다. `distance()`와 `_measure_locked()`은 바꾸지 않는다.
- **Rationale**: 2026-12-18 코드 대조에서 `PairDistance.__post_init__`의 검사는 category(쌍 정의에서 오므로 항상 유효),
  distance(`_to_float`), points(`np.zeros(6)`에서 오므로 항상 `(2,3)` float64)뿐이다. 패치는 반환하지 않는 쌍에도
  `_to_float`을 같은 조건으로 부르므로 오류 종류·필드·메시지가 같다(spec FR-002).
- **Alternatives considered**: 최근접점 배열 재사용(E09) — 범위 밖. `_measure_locked`도 `_pair_distance`를 쓰게 정리 —
  공개 경로 변경이라 최소 변경 원칙에 어긋나고 이득이 없다.

## R3. E08-A: 공유 계산식 설계

- **Decision**: `transforms.py`에 검증 없는 내부 계산 두 개를 둔다.
  - `_hamilton(a, b)`: Hamilton 곱의 네 성분 식. 공개 `quat_multiply()`는 기존 검사(`check_vector`) 뒤 이 함수를 쓰고 `_ro`로
    감싼다.
  - `_pose_error_values(pa, pb, qa, qb)`: 켤레 `(w, −x, −y, −z)` → `_hamilton` → `2·atan2(‖xyz‖, |w|)`와 위치 거리. 공개
    `pose_error()`는 기존 검사 네 개(`check_vector`×2, `check_quaternion`×2) 뒤 이 함수를 쓴다.
  - 내부 `_pose_error_poses(a, b)`: 두 입력이 정확히 `Pose`이면 유한성·단위 norm만 공개 경로와 같은 순서로 확인하고(위반 시
    공개 검사 함수를 불러 같은 오류), `_pose_error_values`를 쓴다. 아니면 `pose_error()`에 위임한다. `replay.py`의
    `_physics_tick()`만 이 함수를 쓴다.
- **Rationale**: clarify 결정과 헌법 V(계약의 산술을 따로 구현하지 않음)를 지킨다. 연산 순서·피연산자가 기존 식과 같으므로
  IEEE 754 결과가 같다. 켤레의 `x·(−1.0)`과 기존 `v * [1, −1, −1, −1]`은 같은 값이다. 공개 함수의 비트 단위 동등성은
  R6의 변경 전후 비교와 공개·내부 비교 시험으로 확인한다.
- **Alternatives considered**: (a) 내부 경로가 공개 `quat_multiply(quat_conjugate(...))`를 그대로 부름 — 내부 경로에서 다시
  검사·복사 두 번이 생겨 E08-A 이득 대부분을 잃는다. (b) E11처럼 식을 따로 둠 — clarify에서 기각.
- **위험**: E11과 코드가 다르므로 E08-A의 성능 효과가 E11 값(Warm Cylinder 물리 +10.5~11.3%)과 다를 수 있다. 대표 물리
  관문(spec FR-022)은 세 변경의 통합 효과로 판정하므로, E06 효과와 합쳐 관문을 넘는지 공식 측정으로 확인한다. 공식 pilot에서
  W-P-CYL 개선율이 관문 근처면 측정 전에 보고하고 멈춘다.

## R4. E06 반영 범위

- **Decision**: E06 패치를 그대로 반영한다(읽기 전용 `_EYE3`, 원소별 `|MᵀM − I| ≤ tol` 판정, `np.isfinite(m).all()`).
- **Rationale**: `rtol=0`이고 `I`가 유한하므로 `np.allclose`의 판정식과 같다. NaN 비교는 거짓이라 overflow로 생긴 NaN도
  거부된다. 오류 순서·메시지는 그대로다.
- **Alternatives considered**: 행렬→Quaternion 최적화(E07) — 범위 밖.

## R5. 공식 시험 구성

- **Decision**: 기존 시험을 그대로 두고 다음 새 시험 파일을 더한다. 기대값은 독립 기준(해석해, `tests/reference/`의 별도
  구현, 판정식의 직접 구현)에서 얻는다.
  - `tests/integration/test_collision_result_selection.py` (E05): 거리 호출 수·순서, 결과 객체 생성 대상, 최소 거리 동률,
    margin 직전·경계·직후, 단일·복수 위반과 최소/위반 중복, 반환 제외 쌍의 비유한 거리·최근접점·비수치 거리, 유효 쌍 없음,
    구간 검사 표본·중단, 반환 배열 독립성·읽기 전용.
  - `tests/unit/test_rotation_validity.py` (E06): 독립 `np.allclose` 판정과의 일치(허용차 안·경계·밖), 행렬식 경계, 반사·특이·
    스케일·전단·NaN/Inf·overflow, shape·dtype, 오류 순서·메시지, `_EYE3` 읽기 전용, 입력 불변성.
  - `tests/unit/test_pose_error_paths.py` (E08-A, spec FR-013): 공개·내부 결과의 float64 비트 단위 동일성, 반환 자료형·순서,
    q/−q·미세·π 부근·고정 seed, 비유한·영·비단위 Quaternion(norm 허용차 안·경계·밖), Pose 하위 타입·비 Pose 입력, 오류
    종류·코드·필드·메시지, 입력 불변성. `quat_multiply`의 해석 기준 시험도 여기 둔다.
  - 물리 실행 step별 공개·내부 일치는 `tests/integration/test_replay_physics.py`에 시험 하나를 더한다.
- **Rationale**: 기존 시험 1,359개(E11 수집 수)는 공개 동작을 덮고, 새 시험은 세 변경이 바꾼 내부 경계를 직접 덮는다.
  허용차는 `configs/validation/tolerances.yaml`에서만 읽는다.
- **Alternatives considered**: 변경 전 코드 출력을 기대값 파일로 저장 — 헌법 III 위반. 변경 전후 비교는 R6의 비교 도구에서
  한다.

## R6. 변경 전후 기능 비교와 메타데이터 구분

- **Decision**: 변경 전후 비교는 pytest 밖의 비교 도구(`tests/perf/`)로 한다. base와 후보 커밋을 `git archive`로 같은 배치
  폴더의 독립 사본에 풀고, 같은 입력으로 각각 실행한 결과를 정규화해 비트 단위로 대조한다. 구분 규칙은
  `contracts/perf-comparison.md §기능 결과 정규화`에 정한다.
  - 대조: 판정·거리·최근접점·위반 목록과 순서·진단, 참조·실제 관절/TCP·오차·접촉, step·표본 수, 종료 상태·오류 코드.
  - 제외(메타데이터): 실행 ID, 시각, 절대 경로, Git 정보, 경과 시간·CPU·RSS 등 계측 열.
- **Rationale**: 헌법 III(변경 전 출력은 독립 기준이 아님)과 VIII(동등성 검증)을 함께 지킨다. E11의
  `records.py`·`compare_*.py` 방식을 따른다.
- **Alternatives considered**: pytest 안에서 base 사본을 import — 같은 패키지 이름이 충돌하고 시험 수집이 복잡해진다.

## R7. 성능 비교 절차

- **Decision**: E11 절차를 그대로 쓴다. 11개 조건(spec FR-022, `contracts/perf-comparison.md §조건`), Warm 준비 3회(집계
  제외), 조건당 pilot 1쌍 이상, 본 배치 40쌍, 새 배치 독립 재확인 40쌍, A→B/B→A 교대, `perf_counter_ns`, 선형 분위수,
  대응쌍 bootstrap 5,000회 고정 seed 95% CI, 대상 재확인 1회 규칙, 무효 쌍 양쪽 제외. 도구는 E11 스크립트에서 필요한
  부분(워커·Warm/Cold 실행·집계·환경 기록·기능 비교)만 `tests/perf/`로 옮겨 공식 코드로 둔다.
- **Rationale**: 수용 기준을 E11 관문 그대로 쓰기로 했으므로(spec FR-022) 측정 방식도 같아야 판정이 같은 뜻을 갖는다.
  `experiment/`는 Git 미추적이라 재현 절차(spec FR-021)를 위해 도구를 저장소에 둬야 한다.
- **Alternatives considered**: `experiment/` 스크립트를 그대로 호출 — 저장소 밖 자료에 기대게 되고 다른 환경에서 재현할 수
  없다. pytest-benchmark 같은 새 의존성 — 헌법의 새 의존성 승인 절차가 필요하고 쌍별 교대 측정을 지원하지 않는다.
- **추정 소요**: E11 실측으로 본 배치 약 1시간 30분, 재확인 같은 수준. 측정 중에는 다른 작업을 하지 않는다.

## R8. 기록 위치

- **Decision**: 원시 기록(조건 YAML, 사본, 쌍별 값, 재생 기록)은 `runs/perf/<batch-id>/`(Git 무시)에 둔다. 판정에 쓰는 요약
  (`summary.json`, `summary.md`, 환경·버전·해시, 무효 사유)은 `records/core-optimization/<batch-id>/`에 커밋한다. pytest 세션 기록(`--motionlab-record-dir`)은 섞이지 않게 `records/core-optimization/pytest/`에 둔다. 최종 판정과
  시험 결과는 `specs/004-core-optimization/validation/`에 쓴다.
- **Rationale**: `docs/architecture.md §외부 의존성과 저장소 구조`의 `records/` 용도(성능 기준선 기록)와 맞고, 원시 자료는
  배치당 100–200 MB라 저장소에 넣지 않는다(E11 실측).
- **Alternatives considered**: 원시 자료 전부 커밋 — 크기가 과하다. `experiment/`에 기록 — Git 미추적이라 근거가 남지 않는다.

## R9. Windows 회귀와 추가 계측 범위

- **Decision**: Windows 쪽 코드는 바뀌지 않으므로 새 계측기를 만들지 않는다. 회귀는 기존 Windows 전체 시험(23개)과 승인 경로
  7개(정상 6, 기대 충돌 1)의 Viewer 실행 결과·기록을 headless 결과와 대조하는 것으로 한다. 1배속 시간 오차는 기존 기준
  (`configs/validation/tolerances.yaml` `windows`)을 쓴다. 명령별 Viewer 지연을 3쌍씩 재는 별도 계측은 하지 않는다.
- **Rationale**: 착수 문서가 "추가 Windows 계측 범위"를 착수 중 결정 항목으로 넘겼다. Core 계산만 빨라지고 통신·표시 형식은
  같으므로 기존 정량 기준이 회귀를 충분히 잡는다. E11도 같은 판단으로 정량 검증을 충족했다.
- **Alternatives considered**: 명령 ID별 Viewer 지연 계측기 추가 — Windows 코드 변경이 필요해 CON-005 범위의 위험만 늘린다.
- **Windows 실행 규칙**: Windows venv Python은 PowerShell에서 `&`로 부른다(`AGENTS.md`). 경로·버전은 시험 전에 다시 확인한다.

## R10. Benchmark 재검증

- **Decision**: 승인된 E01 v6 36사례를 원본을 보호한 사본으로 base와 후보에서 각각 재검증하고, 사례별 비교 상태·진단·추적
  정보를 대조한다. 기존 MATCH 28 / MISMATCH 8(E11 기준 수치, 공식 실행으로 다시 확인)의 분류가 같아야 한다.
- **Rationale**: spec SC-004, 헌법 II(원본 읽기 전용).
- **Alternatives considered**: 후보만 재검증하고 기존 기록과 비교 — 기존 기록의 실행 ID·시각 차이만 구분하면 되지만, base도
  같은 배치에서 실행해야 환경 차이를 배제할 수 있다.

## R11. 작업 순서

- **Decision**: 기준·해시·도구 준비 → E05 반영과 시험 → E06 반영과 시험 → E08-A(공유 계산식) 반영과 시험 → 전체 Ubuntu
  시험 → 기능 비교·Benchmark·Windows 회귀 → pilot → 본 배치 → 독립 재확인 → 문서·완료 판정.
- **Rationale**: E06과 E08-A는 같은 `transforms.py`를 바꾸므로 순서대로 하고, 각 변경 뒤 관련 시험을 통과시켜 원인을 좁힌다.
  성능 측정은 정확성 확인 뒤에만 의미가 있다(spec US5).
