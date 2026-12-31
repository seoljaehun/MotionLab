# MotionLab Core — 아키텍처

> **문서 상태** — 확정  
> **갱신일** — 2026-12-31\
> **근거** — `MOTIONLAB-PROJECT-BRIEF.md` §3–5, `MOTIONLAB-FEATURE-NOTES.md` §3–4, §14–16, 로컬 자산 확인, 2026-12-13 공유 계약 담당·결정 시점 승인, [1단계 공유 계약 반영 안내](../specs/001-core-foundation/plan.md#docflow-반영-안내-구현-전에는-고치지-않음), [2단계 공유 계약 반영 안내](../specs/002-benchmark-path-execution/plan.md#docflow-반영-안내-구현-전에는-고치지-않음), `MotionLab-Core-Computation-and-Validation-Specification.md`(계산·검증 명세) §2.3, 2026-12-18 갱신안 승인, 2026-12-19 4단계 완료 반영 승인, 2026-12-21 첨부 `MotionLab-Benchmark-Case-Generation-Specification.md` 및 사용자 승인, [5단계 완료 보고](../specs/005-benchmark-case-generation/validation/completion-report.md), 2026-12-31 사용자 결정

## 구성요소

| 구성요소 | 책임과 입출력 | 관련 요구 | 상태 |
| --- | --- | --- | --- |
| Ubuntu Core · 시뮬레이션·모델·장면 `C01–C03` | 원본 모델과 장면을 로드하고 시뮬레이션 상태·시간·수명주기를 관리한다. | [FR-001](requirements.md), [FR-002](requirements.md), [CON-002](requirements.md) | 확정 |
| Ubuntu Core · 계산·검증 `C04–C08`, `C10` | 단위와 좌표 변환, 링크·TCP 기구학, 기본 동역학, 관절 상태·구동·외력, 충돌·거리·유효성 판정을 담당한다. `C04`는 공통 회전 유효성 및 Pose 오차 규약을, `C08`은 정책상 검사 대상 형상쌍의 거리·유효성 평가와 결과 집계를, `C10`은 수치·입력·오류·미완료 판정의 일관성을 관리한다. | [FR-002](requirements.md), [FR-003](requirements.md), [FR-004](requirements.md), [NFR-001](requirements.md) | 확정 |
| Ubuntu Core · 인터페이스·실행 `C09`, `C11–C12` | 명령을 받고 공통 상태와 검증 결과를 제공한다. `C09`는 공통 데이터 형식과 자료 소유권 계약을 관리한다. YAML 설정, 로그·CSV, 시간·자원 계측을 관리한다. | [FR-005](requirements.md), [NFR-002](requirements.md), [NFR-003](requirements.md), [NFR-004](requirements.md), [CON-005](requirements.md) | 확정 |
| Windows Visualization `V01` | 사용자 명령을 전달하고 Core가 제공한 모델·장면·상태·판정 결과를 표시한다. 공식 카탈로그에 따른 유형·사례 선택, 카메라와 화면 갱신을 관리한다. | [FR-005](requirements.md), [FR-009](requirements.md), [NFR-003](requirements.md), [NFR-004](requirements.md) | 확정 |
| Benchmark `B01` | 공식 공통 Benchmark의 유형·사례 카탈로그, 장면·시작 상태·목표 TCP Pose, 참조 목표 상태·경로·시간표 및 검증·승인 증거를 제공한다. Core는 이 자산을 선택적으로 읽는다. 오프라인 제작 도구는 기존 Core 검사를 이용해 참조 경로를 생성·검증한다. | [FR-001](requirements.md), [FR-006](requirements.md), [FR-007](requirements.md), [FR-008](requirements.md), [CON-006](requirements.md) | 확정 |

## 데이터·제어 흐름

Windows의 장면·관절·실행 명령을 Core가 검증하고 처리한다. Core가 모델·장면·로봇 상태와 계산·검증 결과의 정본이며, Windows는 수신 상태를 동일 모델로 표시한다. 통신 오류가 발생하면 Windows는 오류를 표시하고 정상 상태 갱신을 중지한다. 렌더링 갱신은 물리 시간 및 실행시간 계측과 독립적으로 동작한다.

공식 Benchmark 선택 시 Core는 승인 카탈로그의 사례 식별자로 장면·시작 상태·목표 Pose·참조 경로 및 검증 정보를 연결해 로드한다. Windows는 Core가 제공한 목록과 상태로 유형·사례를 선택하고 기존 재생 기능을 조작한다. 오프라인 제작에서 확정된 참조 경로는 공식 재생 자산으로 제공된다.

## 구성요소 간 약속

| 약속 | 값 또는 정의 위치 | 적용 대상 | 상태·근거 |
| --- | --- | --- | --- |
| 로봇 모델 정본 | [원본 MJCF](../third_party/menagerie/universal_robots_ur5e/ur5e.xml)와 Menagerie 자산을 사용한다. 확인된 Menagerie 커밋은 `8161bba264d7fa7c99ca301e91e7fb44737676ad`다. Home·관절 제한·구동 설정은 원본 MJCF에서 읽고 TCP는 `attachment_site`를 사용한다. | Core, Visualization, Benchmark | 확정 · 프로젝트 인계 §4.1, 로컬 자산 대조 |
| 베이스 충돌 형상 | 단일 `pose_base_proxy`를 `base`에 부착한다. 반지름 `0.075526 m`, 반높이 `0.049551 m`, 로컬 중심 `(0, 0, 0.04955) m`, 로컬 Quaternion `(1, 0, 0, 0)`을 유지한다. | 장면, 충돌, Benchmark | 확정 · 기능 인계 §4, E00 기준 장면 대조 |
| 단위·정밀도·프레임 | 내부는 SI와 `float64`, 화면의 위치·각도는 `mm`·`degree`를 사용한다. World는 오른손 Z-up이며 Base·Link·TCP 프레임을 구분한다. | Core, Visualization, Benchmark | 확정 · 프로젝트 인계 §4.2 |
| 관절·자세 표현 | 원본 J1→J6의 연속 관절각을 사용한다. Pose는 XYZ와 단위 Quaternion `(w, x, y, z)`로 표현한다. RPY는 고정축 X→Y→Z, 회전 행렬은 능동 회전·열벡터, 좌표 변환은 4×4 SE(3)를 따른다. | Core, Visualization, Benchmark | 확정 · 프로젝트 인계 §4.2 |
| 회전 행렬 유효성 | `float64` 3×3 회전 행렬에 공통 유한성·직교성·행렬식 방향성 기준을 적용한다. 수치 및 오류 정의는 [공통 수학 코드](../core/motionlab_core/transforms.py)를 따른다. | 좌표 변환, 기구학, 검증 | 확정 · 계산·검증 명세 §2.3 |
| Pose 오차 | 위치는 유클리드 거리, 방향은 두 자세 사이의 최소 상대 회전각으로 판정한다. 공개 계산과 내부 물리 실행은 동일한 오차 산술·단위·오류 계약을 따른다. [공통 수학 API](../specs/001-core-foundation/contracts/core-api.md) | 계산, 검증, 물리 기반 실행, Visualization | 확정 · 프로젝트 인계 §4.2, 계산·검증 명세 §2.3 |
| 충돌 결과 처리 | 거리 평가와 최소 거리·위반쌍·검사 미완료 판정의 의미는 [충돌 정책](../specs/001-core-foundation/contracts/collision-policy.md)과 [검증 결과 데이터 모델](../specs/001-core-foundation/data-model.md)을 따른다. | 충돌, 검증, Benchmark, 재생 | 확정 · 계산·검증 명세 §2.3 |
| 자료 소유권 | 입력 불변성, 반환 데이터의 독립성과 읽기 전용 속성, 모델·장면·검사 및 요청 자원의 수명주기 계약을 따른다. [공통 데이터 모델](../specs/001-core-foundation/data-model.md), [코드 계약](../core/motionlab_core/contracts.py) | Core, Benchmark, Visualization | 확정 · 계산·검증 명세 §2.3 |
| 실행 모드와 시간 | 기구학적 재생은 참조 관절각을 직접 적용한다. 물리 기반 실행은 원본 위치 액추에이터에 목표 관절각을 전달하고 시뮬레이션 시간을 진행한다. 참조 상태와 실제 상태를 구분한다. | Core, Visualization, Benchmark | 확정 · 프로젝트 인계 §4.3, 기능 인계 §14 |
| 공식 Benchmark 입력과 참조 자산 | 안정적인 유형·사례 ID로 장면과 검증 자산을 연결한다. Pose 기반 Classical Baseline의 공통 입력은 장면, 시작 관절 상태, 목표 TCP Pose 및 요청 제약이며, 참조 목표 관절 상태·참조 경로·임시 탐색 기록은 검증·재생 자료로 별도 관리한다. | Benchmark, Core, Visualization, 향후 Classical Baseline | 확정 · Benchmark 제작 명세 §8–9 |

## 외부 의존성과 저장소 구조

- 시뮬레이션에는 **MuJoCo**, 수학에는 **NumPy·SciPy**, Windows 화면에는 **PySide6·MuJoCo/OpenGL**을 사용한다.
- 공식 Benchmark 제작용 임시 경로 탐색은 Ubuntu WSL2의 `motionlab` conda 환경에서 **OMPL 2.0.2**를 사용한다. 적용 범위는 [CON-006](requirements.md)에 따르며, 환경·바인딩의 실행은 5단계에서 확인했다([착수 전 확인](../specs/005-benchmark-case-generation/validation/preflight.md)).
- 환경 구성과 설치 정보의 출처는 2026-12-13 사용자 제공 첨부 `DEVELOPMENT-ENVIRONMENT.md` §2–5, §7이다. 실행 환경 확인의 근거는 같은 날 MotionLab 대화에 기록한 Ubuntu·Windows 읽기 전용 환경 점검이다.
- `core/`, `visualization/`, `benchmark/`, `third_party/menagerie/`가 각 책임의 상위 위치다. `tests/`와 `configs/`는 지원 구조다.
- `benchmark/`에는 공식 자산(`catalog.yaml`, `review.yaml`, `types.yaml`, `scenes/`, `cases/`, `validation/`)과 오프라인 제작 도구 `motionlab_casegen/`을 둔다. 사용 방법은 [Benchmark 안내](../benchmark/README.md)에 있다.
- `baseline/`은 성능 기준선 기록을 보관한다. 1단계 `core-foundation`의 기준선은 [`baseline/core-foundation/`](../baseline/core-foundation/)에, 4단계 `core-optimization`의 성능·메모리 측정 요약은 [`baseline/core-optimization/`](../baseline/core-optimization/)에 있다. `experiment/`는 Core 최적화 등 독립 실험의 설계, 실행 기록, 검증 결과 및 재현 자료와 Benchmark 사례 제작의 후보·탐색 기록(`experiment/benchmark-generation/`)을 로컬에만 보관하며 Git이 추적하지 않는다.

## 위험과 미결정

1~5단계 공유 계약은 확정이다. 담당 Spec Kit 기능과 구성요소, 결정 시점, 정의 위치는 아래 표에 적는다. 조정 가능한 값은 해당 설정이나 기능 설계 한 곳에서 관리한다.

| 공유 계약 | Spec Kit 기능 | 담당 구성요소 | 결정 시점 | 계약 세부 상태·정의 위치 |
| --- | --- | --- | --- | --- |
| 상태·장면 데이터 형식 — 모델·장면 ID, 관절 상태, 검증 결과 | [core-foundation](roadmap.md#단계) | 공통 데이터 인터페이스 `C09` | **1단계**, Core가 상태·장면 데이터를 사용하는 범위를 설계할 때 | 확정 · [데이터 모델](../specs/001-core-foundation/data-model.md), [코드 계약](../core/motionlab_core/contracts.py) |
| 충돌·유효 판정 — 허용 접촉, 거리 기준, 구간 표본, 검사 미완료 판정 | [core-foundation](roadmap.md#단계) | 충돌·검증 `C08`, `C10` | **1단계**, 충돌 검사 구현 전. 2단계의 Benchmark 재검증에 적용 | 확정 · [충돌 정책](../specs/001-core-foundation/contracts/collision-policy.md), [기본 설정](../configs/collision/default.yaml) |
| 재생 입력과 결과 — waypoint·시간 정보, 참조 관절각과 실제 관절각, 모드별 판정 | [benchmark-path-execution](roadmap.md#단계) | 기구학적 재생·물리 기반 실행 담당과 공통 데이터 인터페이스 `C09` | **2단계**, 두 실행 모드 구현·시험 전 | 확정 · [데이터 모델](../specs/002-benchmark-path-execution/data-model.md), [코드 계약](../core/motionlab_core/contracts.py), [경로 파일 형식](../specs/002-benchmark-path-execution/contracts/path-format.md), 공식 사례 경로의 출처 `benchmark_generated`는 [카탈로그 형식](../specs/005-benchmark-case-generation/contracts/catalog-format.md) |
| Ubuntu–Windows 통신 — 로컬 TCP, 명령·응답, 상태 갱신, 타임아웃, 단절 시 동작 | [windows-integration](roadmap.md#단계) | 시각화 인터페이스 `C11` 주관, Windows Visualization `V01` 공동 확인 | **3단계 초반**, 양쪽 통신 코드 구현 전 | 확정 · [통신 계약](../specs/003-windows-integration/contracts/protocol.md), [프로토콜 2 확장](../specs/005-benchmark-case-generation/contracts/catalog-protocol.md), [공유 코드](../core/motionlab_protocol/) |
| 공식 Benchmark 카탈로그 및 선택·로드 — 유형·사례 ID, 입력·참조 자산, 검증·승인 상태 및 실행 연결 | [benchmark-case-generation](roadmap.md#단계) | Benchmark `B01`, Core `C09`, `C11`, Windows Visualization `V01` | **5단계 초반**, 사례 제작 및 선택 기능 구현 전 | 확정 · [카탈로그 형식](../specs/005-benchmark-case-generation/contracts/catalog-format.md), [통신·화면](../specs/005-benchmark-case-generation/contracts/catalog-protocol.md), [데이터 모델](../specs/005-benchmark-case-generation/data-model.md), [코드](../core/motionlab_core/benchmark_catalog.py) |

Core는 로봇·바닥·베이스 원통을 컴파일한 기본 모델(MJB)을 전송한다. Windows 앱은 같은 MuJoCo 버전으로 MJB를 메모리에서 읽고 Core의 장면 정의에 따라 장애물을 별도로 그린다. Windows의 3D 화면은 PySide6 `QOpenGLWindow`에서 MuJoCo/OpenGL로 렌더링하며 새 상태나 카메라 변경에 맞춰 갱신한다. [모델 로딩 설계](../specs/003-windows-integration/research.md#r4-windows-모델-로딩과-장면-표시), [렌더링 설계](../specs/003-windows-integration/research.md#r7-windows-앱-구조와-렌더링), [Windows 실환경 확인](../specs/003-windows-integration/validation/windows-environment.md).
