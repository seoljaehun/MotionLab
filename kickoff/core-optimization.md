# 착수 문서 — core-optimization

> **작성일** — 2026-12-18\
> **문서 상태** — 확정\
> **검토일** — 2026-12-18\
> **근거** — 사용자 제공 `MotionLab-Core-Computation-and-Validation-Specification.md` §1–7, 2026-12-18 4단계 구성 및 DocFlow 갱신 승인, [E11 실험 설계](../experiment/core-optimization/e11-integration-validation/README.md)와 [실험 결과](../experiment/core-optimization/e11-integration-validation/RESULTS.md), [DocFlow 정본](#따를-프로젝트-항목).\
> **용도** — 기능 착수용 보조 문서. 프로젝트 기준은 DocFlow, 기능 명세와 설계는 Spec Kit에서 관리한다.

## 목표와 범위

4단계 `core-optimization`에서 E11이 선정한 충돌 결과 객체 처리(E05), 회전 행렬 유효성 검증(E06), 물리 실행 내부 Pose 오차 계산(E08-A)을 하나의 기능으로 공식 Core에 반영한다. 기존 사용자 인터페이스와 계산·검증 계약을 보존하면서 처리 비용을 줄이고, 공식 코드의 수치·기능·회귀·성능 검증을 완료한다.

## 따를 프로젝트 항목

- [로드맵](../docs/roadmap.md#단계) 4단계와 [Core 최적화의 추가 성공 기준](../docs/project-overview.md#core-최적화의-추가-성공-기준).
- [공통 요구사항](../docs/requirements.md) FR-001–FR-006, NFR-001–NFR-004, CON-001–CON-005. 특히 회전 유효성(FR-002), 충돌 평가 완전성(FR-003), 참조·실제 Pose(FR-004), 공개 계약 보존(CON-005), [정량 수용 기준](../docs/requirements.md#미결정).
- [아키텍처의 구성요소](../docs/architecture.md#구성요소) 및 [구성요소 간 약속](../docs/architecture.md#구성요소-간-약속). 계산·좌표 `C04/C05`, 충돌·검증 `C08/C10`, 데이터 인터페이스 `C09`와 물리 실행이 변경 대상의 책임을 갖는다. 통신·표시와 Benchmark는 같은 Core 계약을 사용한다.
- [공유 계약](../docs/architecture.md#위험과-미결정), [결정 기록](../docs/decisions.md) DEC-001–DEC-004, [개발 헌법](../.specify/memory/constitution.md) I–VII 및 `AGENTS.md`의 환경·작업 규칙.

## 기능 문서

외부 도구에서 작성한다. 기능 이름은 로드맵의 `core-optimization`을 사용하고 기존 Spec Kit의 기능 번호와 저장소 규칙에 따라 기능 문서 위치를 정한다.

세 기술의 변경과 검증을 하나의 기능에서 관리한다. 기존 `001-core-foundation`, `002-benchmark-path-execution`, `003-windows-integration`의 공개 계약을 참조하고, 변경되거나 추가되는 내부 계약의 정의 위치와 필요한 연계 문서 갱신 범위는 계획에서 명시한다.

## 넘길 메모

### 현재 상태 및 E11 반영 근거

- 기존 1~3단계는 완료됐다. [Windows 통합 완료 보고서](../specs/003-windows-integration/validation/completion-report.md)와 이후 수렴 기록이 기존 기능의 완료 근거다. 4단계는 예정 상태다.
- E11은 2026-12-18에 기존 공식 Core의 독립 사본과 세 패치의 통합 사본을 비교했고, 최종 판정은 **통합 채택 권고**다. 현재 공식 `core/`에는 세 패치가 아직 반영되지 않았으며 E11 결과는 실험 사본의 결과다.
- E11 기준 HEAD는 `fccf01ca8bd1e0ab9d0bf72133acbd2fda336af7`(`main`)이다. 착수 시 실제 HEAD, 변경 대상 코드, 모델·입력·설정 및 기존 변경 상태를 다시 확인한다. 작성 시점의 공식 HEAD는 같은 값이며 DocFlow 갱신과 `experiment/`는 작업 트리에 있다.
- 선정 기술의 패치와 검증 출처는 [E11 manifest](../experiment/core-optimization/e11-integration-validation/patches/manifest.json), [통합 패치](../experiment/core-optimization/e11-integration-validation/patches/e11-integrated.patch), [E11 결과](../experiment/core-optimization/e11-integration-validation/RESULTS.md)를 사용한다. 실험 자료는 읽기 전용 근거로 사용하며 최종 선정 후보와 관련 증거의 범위로 열람한다.

| 선정 기술 | 패치 | 변경 대상 |
| --- | --- | --- |
| E05 | [e05-results-only.patch](../experiment/core-optimization/e11-integration-validation/patches/e05-results-only.patch) | `core/motionlab_core/collision.py` |
| E06 | [e06-rotation-check.patch](../experiment/core-optimization/e11-integration-validation/patches/e06-rotation-check.patch) | `core/motionlab_core/transforms.py` |
| E08-A | [e08-a-pose-validation.patch](../experiment/core-optimization/e11-integration-validation/patches/e08-a-pose-validation.patch) | `core/motionlab_core/transforms.py`, `core/motionlab_core/replay.py` |

통합 패치 SHA-256은 `789270edacd8c0b7adf980d77eb0e4be58aa38e5062a30cfb6d37752b65a7243`이다. 실험의 적용 순서는 E05 → E06 → E08-A이며, E08-A의 `transforms.py` 부분에서 E06으로 인한 줄 이동만 발생했다. 공식 반영 전에 해시·패치 범위·현행 소스 문맥을 대조하고 건식 적용을 확인한다. 세 패치의 개별 적용과 통합 패치 적용은 같은 내용을 만들므로 하나의 방식으로 반영한다. 공식 구현은 이 세 소스 파일을 중심으로 한 최소 변경과 필요한 공식 회귀 시험으로 구성한다.

### 명세에 넘길 동작과 요구

| 사용 시나리오 | 요구되는 결과와 수용 조건 |
| --- | --- |
| 충돌 상태·거리·구간 검사 | 일반 Core API로 검사한다. 정책상의 거리·유효성 평가가 모두 수행되고 최소 거리, 위반 목록, 진단, 판정 및 구간 검사 결과가 공통 계약과 일치한다. |
| 충돌 경계·실패 입력 | margin 경계, 비유한 거리·최근접점, 잘못된 관절 입력 등에서 유효·위반·미완료 및 입력 오류를 구분하고 올바른 정보를 반환한다. |
| 링크·TCP Pose 및 회전 변환 | 유효 회전의 결과와 비정상 회전 입력의 거부가 공통 수학 기준과 일치한다. |
| 물리 실행 | 각 step의 참조·실제 TCP Pose, 위치·방향 오차, 관절 추종·접촉 및 관측·기록 결과가 기존 계약에 부합한다. |
| 자료와 자원 독립성 | 반복 호출, reset, 장면 변경, 종료·예외 이후에도 이전 반환 결과의 독립성과 읽기 전용 속성, 모델·데이터·검사 객체 수명주기가 일관된다. |
| Core 연동 | Benchmark와 Windows는 기존 API·통신·표시 형식으로 같은 결과를 사용한다. 일반 장면·관절 입력의 headless 실행에도 세 기술이 기본적으로 적용된다. |

사용자가 최적화 옵션이나 별도 실행 모드를 선택할 필요가 없다. 기존 공개 API·오류 코드·데이터·통신·기록 형식의 의미, 모델·물리·충돌·시간표·검증 설정은 문서와 코드의 정본을 따른다. 해당 계약의 변경이 필요하면 DocFlow 영향 분석과 사용자 결정을 선행한다.

### E05 — 충돌 결과 객체의 선택적 생성

- 구현 경계는 [`collision.py`](../core/motionlab_core/collision.py)의 `CollisionChecker._check_locked()`이다. 상태를 준비한 뒤 `self._pairs.checked`를 기존 순서대로 순회한다. 검사 대상마다 `mj_geomDistance` 호출 경계에서 거리를 한 번 계산하고, 현재 정책의 거리 상한과 기존 `float64` 최근접점 배열(`np.zeros(6)`)을 적용한다. 구간별 검사 표본과 종료 규약은 기존 `check_interval()`을 따른다.
- 거리 scalar 변환, 거리 절단, 유한성, 최근접점의 형식과 유효성 등 기존 결과 처리에 필요한 검사를 최종 반환 대상 여부와 관계없이 수행한다. 예외 및 오류의 종류·필드·메시지는 기존 동작과 동등하게 유지한다. 거리별 임시 배열 자체의 재사용은 선정 범위에서 제외한다.
- 검사 내부에서 형상쌍 식별자·거리 scalar·최근접점 배열로 최소 거리 후보와 위반 후보를 집계한다. 내부 집계 데이터는 공개 모델에 추가하지 않는다. 최종 반환 시 필요한 최소 거리와 위반쌍의 합집합에만 기존 `PairDistance` 생성자를 사용한다.
- 최소 거리 후보는 엄격 비교(`new_distance < current_min`)로 갱신해 동률 시 최초 쌍을 유지한다. 위반은 `distance <= margin`이며 기존 순회·반환 순서를 보존한다. 최소 거리 쌍이 위반 목록에도 있으면 기존과 같이 한 결과 객체를 공유할 수 있다.
- 비유한 거리 또는 최근접점이 있어 전체 검사를 신뢰할 수 없으면 `INCOMPLETE` 및 기존 미완료 사유를 반환한다. 이때 위반 튜플은 비우고 유효하게 평가된 쌍 중 최소 거리를 유지한다. 유효 쌍이 전혀 없는 경우의 값과 오류 의미는 공통 계약을 따른다. 위반 목록이 비어 있다는 사실만으로 유효 판정을 하지 않는다.
- 직접 `distance()`는 `_measure_locked()`의 기존 한 쌍 평가 및 공개 결과 생성 경로를 유지한다. 구간 검사에서 단일 상태 평가의 변경이 표본·중단·미완료·진단에 영향을 주지 않는지 확인한다. lock, 검사 전용 `MjData`, 반환 배열의 독립적인 읽기 전용 사본과 close/reset 수명 계약을 보존한다.
- E11의 Cylinder 기구학 재생에서 593개 표본, 표본당 47개 형상쌍이며 거리 호출 27,871회가 동일했다. `PairDistance` 생성만 27,871개에서 593개로 줄었다. 이 숫자는 해당 입력에서의 진단 기대값이며 일반 입력에서는 실제 반환 대상 수에 따라 달라진다.

### E06 — 회전 행렬 직접 유효성 검증

- 구현 경계는 [`transforms.py`](../core/motionlab_core/transforms.py)의 `_check_matrix()`와 `_check_rotation()`이다. 공개 입력 변환·shape·dtype·finite 검사를 유지한다. `float64` 3×3 회전은 유한성, 직교성, 행렬식 방향성 순으로 검증한다.
- 기존 `np.allclose(M.T @ M, np.eye(3), atol=tol, rtol=0)`와 같은 원소별 절대오차 조건 `np.abs(M.T @ M - _EYE3) <= tol`의 모든 원소가 참인지 확인한다. `_EYE3`는 모듈 내부의 읽기 전용 3×3 단위 행렬이다. `tol`은 코드의 `_ROTATION_TOL`과 공통 `QUAT_NORM_TOL` 정의를 사용한다.
- 기존의 포함 경계와 행렬식 판정 `abs(det(M) - 1.0) > tol`에 따른 거부 조건, 오류 순서·클래스·코드·필드·메시지를 보존한다. 유한 입력으로부터 중간 연산 overflow/NaN이 생기는 경우도 거부 조건을 동일하게 적용한다. MuJoCo에서 온 회전도 같은 유효성 계약을 적용한다.
- `matrix_to_quat()`, `tcp_pose(q)`, `tcp_pose()`, `link_pose()` 및 관련 좌표 변환에서 기존 회전 산술, 정규화, Quaternion 순서·canonical 부호와 반환 배열 독립성을 확인한다. 행렬→Quaternion 계산의 별도 최적화는 선정 범위에서 제외한다.
- E11 진단은 행렬 1,023개 중 유효 725개의 판정과 변환 결과, FK 상태 123개·Pose 456개의 결과가 동일했음을 확인했다.

### E08-A — 내부 Pose 오차 계산의 중복 처리 감소

- 구현 경계는 `transforms.py`의 공개 `pose_error()`와 내부 `_pose_error_poses()`, [`replay.py`](../core/motionlab_core/replay.py)의 `PathExecution._physics_tick()`이다. 기존 공개 함수는 일반 입력의 완전한 검증 경계로 사용한다.
- 내부 함수는 양쪽 입력이 정확한 `Pose` 타입인 경우에만 생성자가 보장하는 위치 `(3,)`·Quaternion `(4,)`의 shape, `float64`, 독립 배열, 읽기 전용 속성을 활용하여 해당 구조 검사와 입력 배열 복사를 반복하지 않는다. 다른 지원 입력 형식·하위 타입 등은 공개 함수에 위임한다. `Pose`의 구조 보장과 위치·Quaternion의 수치 유효성은 별개의 계약이다.
- 정확한 `Pose` 입력이라도 위치·Quaternion의 유한성 및 단위 Quaternion norm은 매 호출에서 확인한다. 공개 경로와 같은 norm 표현·허용차·검증 순서를 사용한다. 이상 입력은 기존 공개 검증 경로 또는 동일한 검증 함수를 사용하여 공개 함수와 같은 결과나 오류를 반환한다.
- 유효 입력의 계산은 위치 유클리드 거리 `||pB - pA||₂`(m), 기존 순서로 수행한 Quaternion 켤레·곱의 상대 회전 `q_rel`, 최소 상대 회전각 `2 * atan2(||q_rel.xyz||₂, abs(q_rel.w))`(rad)을 사용한다. 연산 순서·정밀도·반환 자료형과 값의 순서를 공개 함수와 동일하게 유지한다. 입력 배열을 변경하지 않는다.
- 물리 경로에서 매 step의 참조 관절 상태와 실제 관절 상태를 각각 FK로 계산해 얻은 `ref_tcp` 및 실제 `tcp`를 내부 함수에 전달한다. 두 FK 호출, 물리 step·timestep·시간표·관측·기록 주기·접촉/추종 판정을 유지한다. 기존 공개 API 및 코드 사용자의 호출 경로에 내부 함수를 공개하지 않는다.
- E11의 통합 코드에는 공개 `pose_error()`와 내부 함수의 Quaternion 산술 중복이 있다. 공식 기능에서는 두 경로의 정상·경계·오류 동등성을 확인하는 자동 시험을 공식 suite에 반드시 포함한다(첨부 명세 §4.4.5, §5.4 및 §7). 산술 구현의 추가 리팩터링은 이 비교 근거와 최소 변경 원칙을 바탕으로 계획에서 검토하고, E11과 다른 구현이면 다시 정확성·성능을 검증한다.
- E11의 Cylinder 물리 재생에서는 3,957 step에 TCP Pose 7,914회, 오차 계산 3,957회가 동일했다. Pose 오차 사례 146개와 물리 표본 1,188개의 결과도 원본과 정확히 일치했다.

### 데이터 모델·공개 계약의 정본

| 항목 | 따를 정의 위치와 변경 경계 |
| --- | --- |
| `Pose`, `PairDistance`, `StateCheckResult`, `IntervalCheckResult` | [1단계 데이터 모델](../specs/001-core-foundation/data-model.md), [코드 계약](../core/motionlab_core/contracts.py). 기존 자료형·공개 필드·프레임·단위·소유권 유지. `PairDistance`의 두 최근접점은 기존 World 좌표 2×3 배열이며 거리 절단 시 의미는 계약에 따른다. |
| 수학 및 충돌 공개 API | [Core API](../specs/001-core-foundation/contracts/core-api.md), [충돌 정책](../specs/001-core-foundation/contracts/collision-policy.md), [기본 충돌 설정](../configs/collision/default.yaml), [수치 검증 설정](../configs/validation/tolerances.yaml)과 `transforms.py`·`validation.py`의 수학 검증 정의. |
| 경로 및 물리 실행 | [2단계 데이터 모델](../specs/002-benchmark-path-execution/data-model.md), [경로 형식](../specs/002-benchmark-path-execution/contracts/path-format.md), [재생 API](../specs/002-benchmark-path-execution/contracts/replay-api.md), [실행 설정과 기록](../specs/002-benchmark-path-execution/contracts/replay-config-and-records.md). |
| 통신 및 표시 | [통신 계약](../specs/003-windows-integration/contracts/protocol.md), [Core 서비스 계약](../specs/003-windows-integration/contracts/service.md), [Viewer 계약](../specs/003-windows-integration/contracts/viewer.md). |
| 원본·변환 데이터 추적 | [Benchmark 추적 계약](../specs/002-benchmark-path-execution/contracts/benchmark-trace.md), [최종 승인 데이터소스](../benchmark/e01_v6/source.yaml) 및 [사례 목록](../benchmark/e01_v6/cases.yaml). |

일반적으로 적용되는 수치 값·정책·데이터 형식의 정본을 중복 작성하지 않는다. 단위·프레임·회전 표현은 DocFlow의 공유 약속과 기존 코드/설정을 함께 참조하고, 내부 설계는 새로운 공개 필드나 설정을 요구하지 않는 범위에서 기술한다.

### 검증 증거 — 공식 자동 시험과 통합 회귀

다음은 첨부 명세 §5의 시험 입력과 E11 진단을 공식 기능의 검증에 연결할 때 보존할 항목이다. 구체적인 시험 함수·태스크 ID는 Spec Kit에서 정한다. 기존 시험을 재사용하고 부족한 검증은 공식 시험으로 추가한다.

| 검증 대상 | 필수 확인 항목 |
| --- | --- |
| E05 정상·경계 | 해석 가능한 거리·최근접점, 독립 기하 기준, Default/Box/Multi 및 고정 seed 유효 관절 상태, 정책상 검사 대상과 호출 수/순서, 최소 거리 동률, 단일·복수 위반, 최소/위반 중복, margin 직전·경계·직후, 자기·베이스·바닥·외부 장애물, 거리 상한/절단과 허용·제외쌍. |
| E05 오류·수명 | 잘못된 관절 입력, 비유한 거리·최근접점, 유효 거리 쌍 없음, 비정상 거리 반환 자료형과 최근접점 미기록 등 거리 함수의 경계 사례, 반환 제외 쌍의 유효성, 정확한 미완료·예외와 진단, 직접 거리와 구간 표본·종료·미완료, 반환 배열 독립성·읽기 전용과 입력 불변성, reset/close/예외 및 지원되는 동시 호출. |
| E06 정상·경계 | 항등·축별·복합·고정 seed SO(3) 및 실제 FK 회전, 작은 각·π 근처, Quaternion 부호와 canonical 표현, 직교성 허용차 안·경계·밖 및 인접 표현, 독립 `np.allclose` 기준과 행렬식 허용차 경계의 방향성 판정. |
| E06 오류·통합 | 반사, singular, 비직교 스케일·전단, NaN/Inf, 중간 overflow, 잘못된 shape·dtype·입력 형식, 공통 오류 발생 순서 및 메시지, 읽기 전용 단위 행렬, 입력·이전 결과 불변성, 공개 회전 변환과 TCP/Link/FK의 독립 기준값 검증. |
| E08-A 정상·경계 | 위치 거리의 해석 기준, 동일 회전과 q/-q, 축별·복합·미세·π 부근 회전, 고정 seed Pose와 실제 TCP 입력. 공개/내부 결과의 float64 비트 단위 동일성, 반환 자료형과 순서 확인. |
| E08-A 오류·통합 | 정확한 `Pose`와 다른 타입, 잘못된 형식, 비유한 위치·Quaternion, 영·비단위 Quaternion, norm 허용차 안·경계·밖, 오류 클래스·코드·필드·메시지, 입력 불변성과 자료 독립성, 물리 step별 참조·실제 Pose 두 호출 및 관측·기록·접촉·추종 결과의 동일성. |
| 전체 기능·독립 기준 | FK·Pose·Jacobian·기본 동역학·구동·외력·거리·충돌, 정상·경계·오류, 두 재생 모드, 정지·일시정지·재개·reset·close·예외 후 재호출, 실행·서비스·기록·자원 정리와 headless 독립성의 전체 Ubuntu pytest. 기존 테스트 임계값과 입력은 보존한다. |
| Benchmark 전체 | 승인된 E01 v6의 36사례를 공식 기준으로 재검증한다. 기존 원본 기대·변환·비교 상태·진단과 추적 정보를 비교하고 신규 불일치, 기존 MATCH 손실, 기대 충돌 누락이 없어야 한다. 기존 불일치의 사유·분류를 기록하고 공식 입력·기존 결과를 보호하는 전용 사본으로 재검증한다. |
| 실제 Windows | 기존 Windows 시험 전체에서 모델·장면·TCP·상태·명령과 화면 일치, 실행 제어, 두 모드, 기대 충돌, 단절·재연결·종료 및 기존 정량 기준을 검증한다. 기존에 승인된 정상 경로 6개와 기대 충돌 경로 1개의 Viewer 실행과 headless 결과·기록을 비교한다. |

- 수치 비교에서는 직접 해석해나 독립 기준 구현, 이미 승인된 입력 등 독립 증거를 사용한다. 원본 대 최적화본의 bitwise 일치는 결과 동등성과 회귀 검증의 증거로 함께 사용한다. 두 경로 사이의 불일치는 원인과 계약 동등성을 확인하고, 특히 공개/내부 Pose 오차 비교는 bitwise 동일성을 수용 기준으로 요구한다.
- 검사 상태·거리·최근접점·위반 목록 및 순서, 참조·실제 관절/TCP·오차·접촉, step·표본 수 및 실행·오류 의미를 대조한다. `samples.csv`, `timetable.csv`, `timeseries.csv`, `contacts.csv` 및 적용되는 summary 필드 등 기능 결과의 정규화·비교 방식을 사전에 정한다. 실행 ID·시각·경로·성능/자원 계측 등의 메타데이터만 비교 대상에서 구분하고, 오류 내용은 별도 시험에서 대조한다.
- 시험 수는 공식 suite의 실제 수집 결과로 보고한다. 기존 시험을 삭제하거나 임의 skip/xfail·허용차 완화·입력 축소를 통해 통과시키지 않는다. 환경 원인·공통 flaky·신규 회귀를 구분하고 최초 실패와 같은 환경에서의 재확인 결과를 보존한다.

### E11의 수용 증거와 한계

다음 값은 2026-12-18 E11의 최종 통합 실측이다. 새로운 공식 구현의 검증 결과 및 수용 기준 확정과 구분한다.

| 항목 | E11 결과 |
| --- | --- |
| Warm Cylinder 기구학 p50 | 본 배치 822.4 → 301.5 ms(63.3% 개선), 독립 재확인 853.9 → 297.2 ms(65.2%), 대상 재확인 816.2 → 293.2 ms(64.1%) |
| Warm Cylinder 물리 p50 | 본 배치 2,344.5 → 1,674.0 ms(28.6% 개선), 독립 재확인 2,326.6 → 1,657.6 ms(28.8%), 대상 재확인 2,325.4 → 1,671.5 ms(28.1%) |
| 전체 지연시간 | 본·독립 재확인 11조건의 p50 전부 개선, p95 최대 악화율 +3.6%로 5% 관문 이내. 대상 재확인 6조건도 모두 통과. |
| 기능·수치 동등성 | 본 440쌍, 독립 재확인 440쌍, 대상 재확인 240쌍의 기능 결과 bitwise 일치. 충돌 진단 146항목, 회전·Pose 진단, 통합 경계 70항목의 비교 차이 0. |
| Ubuntu·Benchmark | 원본·통합 관련 pytest 각각 495개, 전체 pytest 각각 1,359개 통과, 실패·skip 0. 승인 36사례에서 기존 MATCH 28 / MISMATCH 8 동일, 신규 불일치 0. |
| Windows·실시간 | 원본·통합 Windows 전체 각각 23개 및 추가 실행 시험 각각 5개×2회 통과. headless 1배속 비율 0.9992~0.99996. |
| CPU·메모리 | 모든 성능 조건에서 CPU 시간 감소. 메모리는 일부 워커의 할당 시점에 따른 차이가 있으나 지속 증가 없음. |

- 일부 p95 변화율의 95% CI 상한이 +5%를 넘었다. 본 배치의 W-P-CYL·C-K-CYL과 독립 재확인의 C-K-FREE·C-P-FREE·C-P-CYL에 대해 두 대표 조건 포함 6조건을 한 번 추가 확인했고 CI 상한이 모두 음수였다. 유효한 느린 표본은 집계에 포함됐다. 동일 시기에 두 비교군이 함께 느려진 원인 프로세스·Windows 활동·온도는 확인되지 않았다.
- E11에서는 같은 명령 ID별 Viewer 지연·snapshot 수를 별도 계측기로 3쌍씩 측정하지 않았다. 기존 Windows 시험 및 추가 실행으로 정량 검증을 충족했고, 한 대의 WSL2 환경에서 측정했다. 공식 기능의 추가 계측 범위와 이유는 계획에서 확정한다.
- E11의 headless 1배속 첫 시도 12회는 계측 스크립트의 import 조건 오류로 무효였다. 직렬화 함수 분리 후 같은 조건의 재실행이 통과했으며, 최초 무효 기록과 사유도 보존돼 있다. 출처는 E11 `RESULTS.md` §2.7, §4.6이다.
- 공식 시험에는 공개·내부 Pose 오차의 직접 동등성 자동 시험이 아직 없다. E11 진단이 제공한 입력과 결과는 공식 시험 구성의 근거다. 해당 시험 추가와 실제 공식 소스에 대한 전체 재검증은 이번 기능의 완료 전 조건이다.

주요 결과를 재확인할 때 [본 배치 집계](../experiment/core-optimization/e11-integration-validation/runs/20261218T031112Z-YIok0O/raw/summary.json), [독립 재확인 집계](../experiment/core-optimization/e11-integration-validation/runs/20261218T041746Z-7v5t4c/raw/summary.json), [대상 재확인 집계](../experiment/core-optimization/e11-integration-validation/runs/20261218T043950Z-xCj3g0/raw/summary.json), [진단 비교 결과](../experiment/core-optimization/e11-integration-validation/runs/20261218T031112Z-YIok0O/logs/compare-diag.txt), [무결성 감사](../experiment/core-optimization/e11-integration-validation/runs/20261218T031112Z-YIok0O/logs/audit.txt)를 참조한다. 원시 기록·시험 로그·재현 스크립트는 E11 `RESULTS.md` §6.2–6.3에 정리돼 있다.

### 성능 확인과 측정 설계에 넘길 메모

E11의 측정 조건·경계·통계·판정 방식은 [실험 설계](../experiment/core-optimization/e11-integration-validation/README.md) §3–8에 있다. 공식 최적화에서도 동일한 입력·업무량·설정에서 기존 공식 코드와 변경 코드를 쌍별로 비교하는 방식을 추천한다. 실제 기준 버전과 반복 조건, 수용 기준은 공식 시험 전에 명세·계획에서 확정한다.

| 승인된 경로( `benchmark/e01_v6/paths/` 기준 ) | E11 작업량 | 적용 조건 |
| --- | --- | --- |
| `dev-free-long-simple-direct.yaml` (Free) | 기구학 172표본 / 물리 1,855 step | W-K-FREE, W-P-FREE, C-K-FREE, C-P-FREE |
| `dev-obs-box-simple-via-1.yaml` (Box) | 기구학 331표본 / 물리 2,647 step | W-K-BOX, W-P-BOX |
| `dev-obs-cyl-simple-via-1.yaml` (Cylinder) | 기구학 593표본 / 물리 3,957 step | W-K-CYL, W-P-CYL, C-K-CYL, C-P-CYL |
| `edge-hit-obs-simple-direct.yaml` (Edge) | 기구학 315표본, 기대 충돌 | W-K-EDGE |

- **Cold(C)** — 새 Python 프로세스의 정상 실행 시작부터 종료·회수까지 측정한다. import, 설정, 모델·장면 초기화, 계산, 기록, GC와 자원 정리를 포함한다.
- **Warm(W)** — 각 비교군의 준비된 독립 워커에서 `load_replay_config` 진입부터 `execute_replay` 정상 반환 및 요청 자원 정리까지 측정한다. 준비·프로세스 기동과 IPC 왕복은 개별 기록한다. 동일한 요청 초기화 및 자원 소유권 조건을 적용한다.
- **진단** — `check_state`·직접 거리·구간, `_check_rotation`·회전 변환·TCP/Link Pose, 공개·내부 Pose 오차에 대해 호출 수와 호출당 시간, 표본/step당 비용을 확인한다. 계측 래퍼와 프로파일은 전체 시간 측정과 분리한다. API microbenchmark는 같은 입력·호출 수로 E11과 같이 최소 10배치 교대 측정을 추천하며 출력 비교는 측정 경계 밖에서 한다. 초기화·기록·GC와 핵심 계산의 비용을 따로 해석한다.
- **자원·실시간** — monotonic clock 기반 경과 시간 p50/p95, 평균·범위 및 변동 지표, 절감 시간·개선율·속도비, CPU user/system, RSS/peak RSS 및 반복 실행 후 RSS 추이를 기록한다. 시뮬레이션 시간·step과 실제 시간을 구분한다. headless 최고속 계산과 1배속·Viewer 시간은 각각 비교한다. 대기를 포함한 1배속에서는 Core 서비스와 Viewer 각각의 CPU·RSS 및 기존 배속·상태·명령 기준을 함께 확인한다.
- **일반 운용 환경** — WSL2 Ubuntu CPU 및 Windows 기본 실행 환경을 확인하고 전원·부하·affinity·GC·스레드·라이브러리·시간표 설정을 양쪽에서 동일하게 한다. E11의 Balanced 전원, AC 상태, OS 캐시 유지 조건을 참고한다. 정상 검증·로그·step·기록과 자원 정리를 측정 경계에 포함한다. 승인된 환경의 패키지 변경이 필요하면 사용자에게 보고한다.
- **실행 환경 참조** — E11은 Ubuntu `/home/seolj/miniforge3/envs/motionlab/bin/python`과 Windows `C:\Workspace\Environments\robot-control-playground-viewer\.venv\Scripts\python.exe`를 사용했다. 당시 Python은 양쪽 3.14.8, MuJoCo는 3.17.0, NumPy는 2.4.6이었다. 공식 시험 전에 현재 경로와 import·패키지 버전을 다시 확인하고 Windows Python은 PowerShell의 호출 연산자 `&`로 실행한다. 기존 실행·검증 명령은 [1단계 quickstart](../specs/001-core-foundation/quickstart.md), [2단계 quickstart](../specs/002-benchmark-path-execution/quickstart.md), [3단계 quickstart](../specs/003-windows-integration/quickstart.md)를 참조한다.
- **비교군·순서** — 미최적화된 공식 기준과 실제 공식 반영 후보를 각자 독립 프로세스/사본으로 실행한다. E11처럼 11조건에서 각 1쌍 이상 pilot으로 입력·출력·측정 경계를 확인하고, 정해진 Warm 준비 3회(집계 제외), 원본→후보/후보→원본 교대 순서의 조건별 40쌍 본 측정과 새 배치의 독립 재확인을 추천한다. 유효하게 느린 표본은 보존하고, 무효 쌍을 제외할 때 양쪽을 함께 제외해 사유와 보충을 기록한다. 두 측정과 프로파일·회귀 시험을 동시에 하지 않는다.
- **통계** — E11의 선형 분위수(`numpy.quantile`, `method="linear"`), 대응쌍 기반 5,000회 고정 seed bootstrap 95% CI를 참고한다. p50 개선율은 `(원본 p50 - 후보 p50) / 원본 p50 × 100`, p95 악화율은 `(후보 p95 - 원본 p95) / 원본 p95 × 100`이다. CI 경계 교차나 상위 지연 표본의 이상이 있으면 원인을 조사하고 E11과 같이 해당 조건과 두 대표 조건을 각 40쌍씩 새 배치에서 한 번 재확인하는 방식을 추천한다. 유효 실패와 미확인 원인은 보고서에 남기며 지속적인 회귀나 상충 결과의 원인이 해결되지 않으면 최종 판정을 보류한다.
- **추적 기록** — 각 실행의 기준/후보 버전·패치·환경, 모델·장면·경로·설정 ID 및 해시, 조건·배치·pair/run ID, seed·반복·순서·측정 경계, 표본·step·호출 수, 경과 시간·CPU·RSS, 상태·판정·종료 코드·수치 비교·무효 사유를 추적할 수 있게 기록한다. 구체적인 기록 위치와 재현 명령은 계획에 둔다.

#### 기능별 성능 수용 기준 추천안(시험 전 승인 필요)

| 항목 | E11 관문에서 가져온 추천 기준 |
| --- | --- |
| 대표 기구학 | W-K-CYL p50 개선율 ≥10% |
| 대표 물리 | W-P-CYL p50 개선율 ≥10% |
| 지연시간 | 11조건 각각 p95 악화율 ≤5% |
| 재현성·교차 영향 | 본 측정·독립 재확인에서 동일한 관문 충족. 직접 최적화하지 않은 경로에서 p50 5% 이상 악화 시 원인 진단, 지속적인 CPU·메모리 또는 처리 성능 회귀 0. |
| 정확성·기능 | 해당 기능의 모든 구조적 수용 조건, 기존 승인 수치·기능·오류 기준 및 전체 공식 회귀 시험 충족. 신규 결함 또는 원인 미확인 회귀 0. |

기존 Windows 정량 성능·표시 기준은 이미 확정된 [검증 설정](../configs/validation/tolerances.yaml)의 `windows` 절을 사용한다. 새 상태 화면 갱신 평균 20 Hz 이상, 명령 반영 0.5초 이내, 단절 표시 2.5초 이내, TCP 위치·방향 허용차와 1배속 시간 오차 ±5%를 적용한다. 해당 값은 기존 기능의 시험 기준이며 새로운 최적화 절대 실행 시간의 요구로 사용하지 않는다.

### Spec Kit 산출물로 연결할 내용

| 산출물 | 넘길 내용 |
| --- | --- |
| `spec.md` | 기존 사용자 동작·공통 요구 ID, 세 기술의 동작상 의미와 수용 조건, 구조적 효율성, 기존 기능·오류·자료 독립성, 공식 성능 및 회귀 기준에 대한 미결정. |
| `plan.md` 및 `research.md` | E11 선정 근거·해시·최소 변경, 모듈별 기술 설계, 측정·재현 절차, 사용자 승인으로 정할 정량 기준, 검증·산출물 위치, 헌법 준수와 기존 정본의 영향 분석. |
| `data-model.md` 및 `contracts/` | 기존 `Pose`·`PairDistance`·검사·재생 결과와 자료 소유권 참조, 내부 결과 집계 및 공개/내부 오차 동등성, 공유 코드 정의 위치. 변경되는 내부 계약과 기존 공개 계약의 연결. |
| `tasks.md` | 기준·해시·공통 계약 확인 → E05 및 E06/E08-A 설계·반영과 관련 공식 단위/통합 시험 → 전체 회귀·실환경 시험·성능 측정 → 문서 및 완료 검증. 같은 `transforms.py`에 있는 E06·E08-A 변경의 호환성 및 독립 시험 시점을 함께 고려한다. |
| `quickstart.md`, `checklists/`, 검증 기록 | 실제 승인 환경의 headless·Windows 실행, Benchmark 재검증, 성능 비교 재현 절차, 기존·신규 시험 목록과 성공/실패/미실행, 최종 비교 기록 및 문서 정합성. |

## 착수 전 결정 필요

- **착수 조건** — 확정된 [DocFlow 로드맵](../docs/roadmap.md#단계), 1~3단계의 기능 명세·계약·완료 기록 및 E11 통합 결과를 확인한다. E11의 원본 기준과 현재 공식 소스가 같은지, 패치 해시·입력·환경·기존 작업 트리 차이를 대조한다. 공식 소스의 실질적 차이가 있으면 4단계의 적용 기준을 확인한 뒤 구현한다.
- **착수 전 결정** — 현재 DocFlow 작성 범위와 대상 기술 세 가지가 확정됐으므로 기능 명세 작성 자체를 막는 미결정은 없다. 공식 구현을 진행할 기준 소스와 적용 범위가 달라졌다면 담당 기능의 계획에서 필요한 판단을 확정한다.
- E11 실험 자료는 작성 시 로컬 `experiment/` 아래에 있으며 Git 미추적 상태다. 후속 세션이나 작업 환경에서 실제 근거 파일을 사용할 수 있는지 착수 시 확인한다.

## 착수 중 결정해도 됨

- E11 성능 관문을 공식 기능의 수용 기준으로 채택할지, 조건별 반복 규모·독립 재확인 범위·성능 산출물 보관 형식을 어떻게 구성할지는 기능 명세/계획에서 사용자와 확정한다. 추천안은 [기능별 성능 수용 기준](#기능별-성능-수용-기준-추천안시험-전-승인-필요)에 정리했다.
- 기존 공식 시험 중 재사용할 항목과 신규 자동 시험 위치, 공개/내부 Pose 오차의 유지보수 방법, 추가 Windows 계측 범위 및 기존 기능 계약 문서 참조 방식은 설계와 작업 분할에서 결정한다. 기존 공개 계약·승인 허용차를 바꿀 권한은 위임되지 않았다.

## 완료 판정

- **구현 전 조건** — 공식 기준 소스와 E11 패치·manifest의 대조, 미반영 상태와 범위 확인, 기존 공통 계약·환경·자료 및 적용 경계를 확인한다. 변경 파일과 직접 동등성 시험을 포함한 공식 시험 계획을 명확히 한다.
- **시험 전 조건** — 기능의 정량 수용 기준, 비교군·환경·경로·반복 규모·집계·재확인·무효 처리, 기능 결과 비교에서 구분할 메타데이터, 기록 위치와 원본 보호 방식을 확정한다. 공통 수치 기준은 기존 정본을 사용한다.
- **완료 기준 위치** — [로드맵 4단계](../docs/roadmap.md#단계), [Core 최적화의 추가 성공 기준](../docs/project-overview.md#core-최적화의-추가-성공-기준), [공통 요구사항](../docs/requirements.md) 및 해당 Spec Kit 기능의 승인된 수용 기준과 검증 기록.
- **완료에 필요한 증거** — 세 기술의 공식 적용과 필수 유효성 평가·출력·오류·소유권 검증, 공개/내부 Pose 오차 공식 자동 시험, 전체 Ubuntu·Benchmark·실제 Windows 회귀 시험, 재현 가능한 성능·CPU·메모리 기록과 승인 기준 판정, 최종 문서·코드·설정 일치 확인. 실제 성공·실패·미실행·한계를 기록하고, 미완료 항목은 완료로 판정하지 않는다.

## 범위 밖

- E11에서 선정하지 않은 E07의 `mju_mat2Quat`, E08-B의 `mju_mulQuat`, E09 거리 배열 재사용, E10 모델 복사·공유·캐시 및 별도의 장면·초기화 최적화.
- 새 모델 공유·`MjData` 공유·전역 가변 캐시, 새로운 충돌 조기 종료나 근사 검사, 구간 표본·거리 호출·물리 step·기록 생략, 허용차나 정밀도 완화, 새 병렬화·GPU·네이티브 확장·물리 엔진 변경.
- 모델·원본 자산·공통 정책·공개 API·자료형·통신·기록 스키마 변경, 새로운 설정·모드·사용자 UI·외부 의존성의 추가, Benchmark 특정 입력에 특화한 처리. 프로젝트의 [범위와 비범위](../docs/project-overview.md#범위와-비범위)와 `CON-005`를 따른다.
