# 착수 문서 — benchmark-case-generation

> **작성일** — 2026-12-21\
> **문서 상태** — 확정된 제작 방향과 세부 명세 입력\
> **근거** — 사용자 제공 `MotionLab-Benchmark-Case-Generation-Specification.md` §1–13, 2026-12-21 5단계 구성 및 DocFlow 갱신 승인, [DocFlow 정본](#따를-프로젝트-항목).\
> **용도** — 기능 착수용 보조 문서. 프로젝트 기준은 DocFlow, 기능 명세와 설계는 Spec Kit에서 관리한다.

## 목표와 범위

5단계 `benchmark-case-generation`에서 MotionLab의 공식 공통 Benchmark를 구축한다. 대표적인 UR5e 이동·자세 변화·작업 공간 접근·충돌 회피 사례를 제작하여 Core와 향후 Classical Baseline의 성능 검증·비교에 공통으로 사용할 수 있게 한다. 유형별 장면, 시작 상태, 목표 TCP Pose, 검증된 참조 경로, 실행 시간표와 승인 증거를 확보한다. 기존 Windows Visualization에서 사례를 선택·로드·실행할 수 있도록 연동하고 E01 공식 사례를 교체한 뒤 전체 회귀 검증을 완료한다.

## 따를 프로젝트 항목

- [로드맵](../docs/roadmap.md#단계) 5단계 및 [공식 공통 Benchmark의 추가 성공 기준](../docs/project-overview.md#공식-공통-benchmark의-추가-성공-기준).
- [공통 요구사항](../docs/requirements.md) FR-001–FR-009, NFR-001–NFR-004, CON-001–CON-006. 특히 사례 구성 FR-007, 경로·실행 검증 FR-008, 선택·실행 통합 FR-009, 추적성 FR-006, 오프라인 제작 경계 CON-006.
- [아키텍처](../docs/architecture.md)의 구성요소 B01, C01–C12, V01, 공식 Benchmark 입력과 참조 자산, [공유 계약](../docs/architecture.md#위험과-미결정).
- [결정 기록](../docs/decisions.md) DEC-001–DEC-005, [개발 헌법](../.specify/memory/constitution.md) v1.2.0 원칙 I–IX 및 `AGENTS.md`의 환경·작업 규칙.

## 기능 문서

외부 도구인 Spec Kit에서 하나의 기능으로 작성한다. 기능 이름은 `benchmark-case-generation`을 사용한다. 기존 기능은 001~004이며 차기 번호와 경로는 착수 시 저장소 기준에 따라 확인한다. 공통 기반, 10개 유형의 독립 제작·검증·승인, 공식 자산 전환 및 통합 검증을 한 기능에서 관리한다.

## 넘길 메모

### 선행 상태 및 계약

1~4단계는 완료 상태다. [4단계 완료 보고](../specs/004-core-optimization/validation/completion-report.md)의 최종 판정은 PASS다. 착수 시 현행 HEAD와 작업 트리, 공식 자료·설정 및 시험의 기준을 확인한다. E01 v6의 기존 재검증 36사례(MATCH 28, MISMATCH 8)는 이전 단계의 기록이다. 현재 사례·경로와 재검증 목록에 의존하는 로더·서비스·화면·시험·문서 참조를 파악하고 전환 범위를 정한다.

| 항목 | 기존 정본과 확인 범위 |
| --- | --- |
| 모델·상태·장면 | [Core API](../specs/001-core-foundation/contracts/core-api.md), [장면 형식](../specs/001-core-foundation/contracts/scene-schema.md), [코드 계약](../core/motionlab_core/contracts.py). 원본 UR5e, attachment_site TCP, 연속 J1→J6, 실제 관절 한계 및 기존 단위·좌표 규약 사용. |
| 충돌·거리·구간 | [충돌 정책](../specs/001-core-foundation/contracts/collision-policy.md), [공식 설정](../configs/collision/default.yaml). 현행 margin 0.002 m, 최대 관절 표본 간격 0.005 rad를 실제 설정에서 읽어 적용한다. 자기·베이스·바닥·장애물 검사, 허용 접촉 및 미완료 의미 유지. |
| 경로·시간표·실행 | [경로 형식](../specs/002-benchmark-path-execution/contracts/path-format.md), [재생 API](../specs/002-benchmark-path-execution/contracts/replay-api.md), [실행 설정과 기록](../specs/002-benchmark-path-execution/contracts/replay-config-and-records.md), [수치 허용차](../configs/validation/tolerances.yaml). |
| 서비스·통신·화면 | [서비스 계약](../specs/003-windows-integration/contracts/service.md), [통신 계약](../specs/003-windows-integration/contracts/protocol.md), [Viewer 계약](../specs/003-windows-integration/contracts/viewer.md), [서비스 설정](../configs/service/default.yaml), [카탈로그 로더](../core/motionlab_core/service/catalog.py). |
| E01 전환 조사 | [현행 사례](../benchmark/e01_v6/cases.yaml), [재검증 보고](../benchmark/e01_v6/revalidation-report.md), [기존 추적 계약](../specs/002-benchmark-path-execution/contracts/benchmark-trace.md). 기존 `benchmark/motionlab_benchmark/`, `tests/`, 서비스·CLI·Viewer의 전용 활성 참조도 조사한다. |

### 유형별 제작 후보 (첨부 §2–3)

다음은 제작 순서와 대표 후보이며, 실제 장면 치수·배치·관절 상태와 승인 사례는 검증 과정에서 확정한다. FR-007의 유형별 2~3개 구성에서 세 번째 후보는 의미 있는 다양성이 있을 때 채택한다.

| 순서 / 유형 ID | 대표 후보 | 제작 의도와 수용 조건 |
| --- | --- | --- |
| 01 `open-space` | Short Move, Long Move, Large Pose Change | 기본 바닥과 자유 공간. 유효한 직접 연결을 중심으로 눈에 띄는 위치 이동 또는 큰 자세 변화. |
| 02 `single-obstacle` | Box Side Detour, Cylinder Detour, Box Overpass | 자연스럽게 지지된 택배 상자 또는 원통. 대표 사례의 직접 연결에서 지정 장애물 위반을 확인하고 뚜렷하게 측면·상부를 우회. |
| 03 `barrier` | Around Edge, Over Barrier, Alternative Side | 작업 공간을 구분하는 실제 벽·칸막이. 로봇 전체가 벽 끝 또는 위를 통과. |
| 04 `cluttered-space` | Multi-Obstacle Detour, Clutter-to-Clutter, Different Route | 의미 있는 여러 장애물(초안 3~5개 내외). 복수 물체가 실제 이동·접근에 영향을 주는 장면. |
| 05 `tabletop` | Below-to-Above, Tabletop Object Detour, Table Approach/Retract | 지지 구조를 갖춘 작업대와 필요한 상판 물체. 아래·옆에서 상판 접근, 물체 우회 또는 철수. |
| 06 `shelf` | Outside-to-Compartment, Inter-Level Move, Retract-and-Reach | 측판·수평 선반으로 형성된 칸과 층. 입구를 통해 진입·철수하고 다른 층으로 이동. |
| 07 `narrow-passage` | Enter Passage, Through Passage, Directional Passage | 양측 경계가 형성한 제한 공간으로 진입·통과·자세 변화. 통로 치수와 링크 여유 기록. |
| 08 `container` | Outside-to-Inside, Inside-to-Outside, Different Approach | 바닥·측벽·개방 입구의 실제 내부 공간. 대표 사례의 한 끝점 TCP는 내부, 다른 끝점은 외부이며 입구를 경유. |
| 09 `self-collision` | Fold-to-Unfold, Posture Transition, Different Link Interaction | 기본 바닥의 자유 공간. 시작·목표 유효, 직접 연결에서 현행 정책의 self 위반을 확인하고 링크 간 회피. |
| 10 `ground` | Low-to-High, Ground Avoidance, Low Reach Transition | 바닥 근접 작업·이동. 대표 회피 사례의 직접 연결에서 floor 위반 확인, 최종 경로는 유효. |

- 물체는 Box, Cylinder 및 현행 지원 primitive를 활용해 구성한다. 바닥·상판·지지 구조의 배치와 치수를 UR5e 가동 범위에 맞추고 실제 물리 형상과 화면의 위치·크기·방향을 일치시킨다. 환경은 무광 갈색·베이지·회색·차분한 청색 등으로 표현하며 상태·충돌 색상과 구분한다.
- 모든 사례에 명확한 주동작과 충분히 구별되는 시작·목표·경로가 있도록 설계한다. 인위적 미세 간극, 관절 한계에 가까운 억지 자세, 거의 동일한 미러링, 불필요한 왕복·과도 회전을 피한다. 거리·각도·경로 길이·여유는 유형 특성에 맞게 기록한다.
- MotionBenchMaker 및 MπNets는 작업 공간의 개념 참고 자료로 사용할 수 있다. 참고 시 링크와 개념을 기록하고 장면·메시·경로·관절값은 독립 제작한다. Base 충돌 전용 유형은 범위에서 제외하되 기존 Base 검사 규약을 모든 사례에 적용한다.

### 사례 생성과 임시 플래닝 (첨부 §4–6)

- 유형의 의도와 예상 직접 연결 판정을 먼저 정한다. 실제 작업 영역·방향·자세를 기준으로 두 유효 끝점을 선별하고, 공개 FK에서 목표 TCP Pose를 산출한다. 무작위 관절 상태의 유효 조합은 의도와 시각적 차이를 검토한 후 사용한다.
- `q(t) = q_start + t * (q_goal - q_start)`의 관절 공간 직접 연결을 Core 구간 검사로 먼저 평가한다. 유효하고 의도가 충족되면 그대로 참조 경로 후보로 사용한다. 우회가 목적이나 직접 연결이 유효한 경우 장면 또는 끝점을 조정한다. 의도한 위반이 발생하면 임시 플래닝으로 진행하고, 다른 유형의 위반 또는 미완료·오류는 원인을 확인한다.
- 임시 도구는 Ubuntu WSL2의 `motionlab` conda 환경에서 OMPL 2.0.2를 CPU/headless로 실행한다. 설치 완료는 사용자 첨부의 정보이며, 실제 버전·import·RRT-Connect/PRM 최소 실행 및 Python 바인딩의 콜백·RNG·자원 수명은 착수 중 확인한다. 패키지 변경은 사용자 담당이다. Core·공식 실행·Classical Baseline의 OMPL import 및 런타임 의존성 분리를 시험으로 확인한다.
- 6차원 `RealVectorStateSpace`의 실제 관절 한계와 Core의 공개 상태 검사 및 구간 검사 계약을 OMPL의 상태·Motion Validator에 적용한다. 상대 해상도와 rad 단위 상한을 구별하고 두 끝점과 전체 edge가 검사되는지 시험한다. 독립 시도는 순차 실행하고 가변 상태의 스레드 간 공유를 피한다.

| 탐색 순서 | 기본 예산 | 성공·실패 처리 |
| --- | --- | --- |
| 직접 연결 | 사례당 1회 판정 | 유효하고 의도 충족 시 추가 탐색 종료. |
| OMPL RRT-Connect | 최대 3개의 고정 seed, 각 30 s | 정확해를 독립 검증에 전달. 검증 통과 시 종료. |
| OMPL PRM | 최대 2개의 고정 seed, 각 120 s | RRT-Connect에서 검증된 정확해 미확보 시 사용. |

기본 탐색 상한은 사례당 330 s이며 별도 로드·최종 검증·기록 시간은 제외한다. 예시 seed는 RRT-Connect 101, 202, 303 및 PRM 404, 505이며 실제 초기화 방법과 seed는 계획에서 확정한다. 예산 내 미발견은 `UNRESOLVED`로 기록한다. 정확해만 사용하며 근사해·부분 경로·끝점 덮어쓰기를 금지한다. 중간 waypoint 제거 등 단순 정리는 Core 구간 검사와 의도 확인 후 가능하며 정리 전후를 보존한다. 동일 seed의 시간 제한 탐색 경로가 항상 바이트 동일하다고 가정하지 않고 승인된 경로 파일을 재현 자산으로 삼는다.

### 검증과 기록 (첨부 §7)

| 항목 | 세부 명세에 넘길 수용 조건 |
| --- | --- |
| 장면 및 끝점 | 형상·기하·식별자 정합, 유한 float64 6축, 실제 관절 한계·상태 유효, FK 목표 Pose 일치. 직접 연결의 기대 판정과 관련 위반쌍 및 위치 기록. |
| 최종 경로 | 플래너와 별도 실행에서 모든 waypoint와 모든 인접 구간을 Core로 검증. 기본 추가 검증 간격은 실제 최대 관절 표본 간격의 절반(현행 설정 예 0.0025 rad). 각 구간 N=max(1, ceil(max(abs(q_next−q_prev))/h)) 분할, 양 끝점 포함. 공식 정책과 보강 표본 모두 위반·미완료 0건. 정리·시간표 변환·저장 후 재로딩 시 재검증. |
| 기구학적 재생 | 기존 경로 형식·보간·실행 시간표에 따른 실제 참조 상태, 시작·끝 정합, 충돌 검사 및 완료 결과 확인. 시간표는 단조 증가·유한값, 단순하고 보수적인 규칙으로 시간화하고 규칙·총시간 기록. |
| 물리 기반 실행 | 기존 actuator·timestep·허용차를 사용해 실제 운동, 참조 대비 관절·TCP 위치·방향 오차, 접촉·충돌·최종 도달을 검증. 실패 시 경로·시간표·설정 정합을 분석하여 재작성·재검증. |
| 실패·제한 | 기하·기구학 성공과 물리 실패/대기 상태를 구별한다. 물리 실행 수용 기준 미충족 후보는 정상 합격으로 계산하지 않으며 기구학 전용 공식 사례는 명시적 사용자 예외 승인과 제한 표시가 필요하다. |

표본 기반 유효성의 범위는 CON-003을 따른다. Core로 생성·검증한 기대 판정과 참조 경로는 공통 입력 및 회귀 자료로 사용하고, 독립 기준값 시험은 헌법 III·IX에 따라 유지한다.

- 사례별 시작·목표 TCP XYZ와 위치 차이(mm)·방향 변화(°), 관절별 변화량(°), 관절 경로 길이(rad, 인접 L2 합), waypoint 수·최대 간격, 최소 거리 및 형상쌍, 위반·미완료 수·표본 해상도·실패 위치를 기록한다. 필요한 경우 TCP 경로 길이·우회량과 유형별 접근/통과 관계를 기록한다.
- 모델·장면·정책·설정·경로 ID/해시, 사용 버전(OMPL/MuJoCo/Python), 방법·seed·시간 한계 및 각 시도 결과·정리 전후 기록, 참조 총시간, 두 모드 실행 결과, 경과 시간·CPU·메모리, 실행 명령 및 검증 증거를 연결한다. 탐색 실패·오류·미완료를 구분한다.

### 데이터 모델과 Windows 연동 (첨부 §8–9)

- 기존 장면·경로 로더와 형식을 우선 재사용한다. 논리적 공식 자산은 `benchmark/catalog.*`, `benchmark/scenes/`, `benchmark/cases/<type-id>/<case-id>/`, `benchmark/validation/` 및 사용 안내로 구성한다. 임시 도구·후보·시도·실패 기록의 제안 위치는 `experiment/benchmark-generation/`이며 실제 파일 형식·위치·재현 방법은 계획에서 결정한다.
- 필수 논리 필드는 `type_id`, `case_id`, `display_name`, `description`, `motion_intent`, `scene_id`, `scene_ref`, `start_q`, `goal_tcp_pose`, `reference_goal_q`, `expected_direct`, `direct_evidence`, `reference_path_ref`, `timing_ref`, `validation_ref`, `approval_status`, 모델·설정 식별자다. 유형 내 case ID 및 전체 복합 키의 유일성, 참조 존재 및 일치 여부를 검증한다. 경로와 시간표는 기존 계약상 동일 파일에 담을 수 있다.
- Pose 기반 Baseline에는 아키텍처의 공식 Benchmark 입력 계약을 적용한다. 참조 목표 q·참조 경로·내부 탐색 기록의 입력 누출을 방지한다. 별도 joint-to-joint 비교에서 목표 관절 상태를 입력하는 경우 비교 조건에 명시한다.
- Windows의 유형 선택 → 사례 선택 → 로드 → 기구학/물리 모드 및 실행 제어 흐름을 기존 앱과 서비스에 연결한다. 목록은 정본 카탈로그에서 가져오고 유형 변경 시 이전 사례 목록과 실행 상태를 정리한다. 승인 대기 후보 검토 목록은 명확히 표시하며 공식 카탈로그에는 승인 사례만 등록한다.
- 이전 재생 종료 및 자원 정리 후 정확한 장면·시작 상태·목표 Pose·참조 경로를 로드한다. 누락·잘못된 ID·해시/설정 불일치·통신 오류는 명시하고 로드 성공 및 검증 상태에 따라 실행을 활성화한다. 이전 사례로 조용히 대체하지 않는다. 중복 요청·오래된 상태 메시지와 기존 실행·정지·일시정지·재개·reset·속도 조절·seek 등 공통 기능을 검증한다.
- 장면과 목표 마커·경로 표시를 구별하고 선택적 표시가 필요한지 실제 검토에서 결정한다. FK를 사용한 승인 경로 표시 및 목표 마커는 물리 충돌 형상을 추가하지 않는다. Core를 상태 정본으로 유지하며 카탈로그·선택에 필요한 계약 갱신만 계획에서 정의한다.

### 유형별 승인 및 E01 전환 (첨부 §9–10)

공통 제작·검증 도구와 검토용 카탈로그/선택·로드 기능을 마련한 후 Open Space 유형만 제작한다. 후보 2~3개를 자동 검증하고 실제 Windows에서 사용자가 직접 선택·실행할 상태로 제공한 시점에 작업을 중단한다. 사용자의 승인·수정·제외/교체 결정과 대상·일시를 기록하고 현재 유형을 재검증 또는 확정한 뒤 다음 유형으로 진행한다. 02~10도 동일한 절차를 적용한다. 자동 PASS와 사용자 승인 상태를 각각 기록하고 미승인 사례를 공식 수량에 포함하지 않는다.

각 유형 검토 보고에는 실행 명령/선택 순서, 사례명과 관찰 의도, 직접 연결 VALID/BLOCKED 및 위반 분류, 최종 경로 PASS/FAIL, 물리 PASS/FAIL/PENDING, 시각 승인 대기 여부를 포함한다. 시작·목표 TCP 차이, 위반쌍, 최종 최소 거리·경로 길이·재생 시간 등 핵심 실측치와 미해결 사항을 제공한다. 구조·색상·동작 의도가 명확하고 유형 내 사례가 실질적으로 구별되는지 사용자가 실화면에서 확인한다.

전체 유형 승인 후 E01 전용 공식 사례·장면·경로·메타데이터·카탈로그와 실행/선택 매핑·전용 코드를 교체한다. 헌법 II에 따라 외부 원본 및 이전 단계 검증 증거, 실험·측정 기록, Git 이력을 보존한다. 사전 조사에서 공식 실행용 변환 자산과 역사적 증거를 구분하고 전용 활성 참조를 제거한다. E01 의존 시험은 신규 자산 또는 독립 최소 시험 입력으로 갱신하고 기존 기능의 검증 의도·수용 기준을 유지한다. 최종 활성 참조에서 폐기 ID/경로가 없음을 검증한다.

### Spec Kit에 전달할 내용

| 산출물 | 반영 범위 |
| --- | --- |
| spec.md | 대표 유형·사례 수, 생성·검증·승인 요구, 사용자 선택·실행 동작, 기존 기능 보존·교체 범위 및 수용 기준. |
| plan.md, research.md | 기존 계약·활성 참조 조사, OMPL 바인딩 확인, 제작 및 런타임 경계, 오류·자원·재현 처리, 공통 카탈로그/선택·로드 설계 및 전환 방법. |
| data-model.md, contracts/ | 유형/사례 ID와 데이터 참조·승인 상태, 카탈로그 정본, 새 연결에 필요한 최소 계약, 기존 Core·경로·통신 계약 참조. |
| tasks.md | 공통 기반, 유형 01~10의 독립 제작·검증과 사용자 승인 중단점, 최종 전환과 전체 회귀의 선후 관계. |
| quickstart.md 및 검증 문서 | CPU/headless 작성·검증과 실제 Windows 실행 절차, 사례별 증거·사용자 승인 및 최종 통합 결과. |

## 착수 전 결정 필요

- 기능 명세 작성을 막는 프로젝트 수준의 미결정은 없다. 1~4단계 완료 상태와 위 선행 계약, 사용자가 제공한 원본 명세를 확인한다.
- 실제 구현 전에는 공식 카탈로그와 선택·로드 공유 계약, E01 전용 활성 참조의 교체 범위와 원본·과거 기록 보존 기준을 기능 설계에서 확정한다. OMPL 환경 확인에서 문제가 발견되면 실제 원인과 사용자 설치 필요 항목을 보고한다.

## 착수 중 결정해도 됨

- 유형별 채택 후보·장면의 실제 형상·치수·배치·시작/목표 관절 상태·경로 및 실행 시간표를 유형별 제작 과정에서 결정하고 승인받는다.
- 카탈로그의 구체 형식·경로·서비스 전달 항목, 기존 GUI에 맞는 버튼과 마커 배치, 임시 도구 위치·고정 seed 초기화 및 검증 증거 형식은 계약·계획에서 정한다.
- 공통 기준을 변경해야 하거나 범위 밖 자료 삭제가 필요한 상황은 영향 분석 및 사용자 결정 후 진행한다.

## 완료 판정

완료 기준은 [5단계 로드맵](../docs/roadmap.md#단계), FR-006–FR-009, CON-006 및 첨부 명세 §12의 B01–B09 관문을 기능 명세와 검증 문서에 연결한다.

| 관문 | 완료 증거 |
| --- | --- |
| B01 구성 / B02 대표성 | 10개 유형과 각각 2~3개 승인 사례, 전체 20~30개. 작업 의도·다양성 및 유형별 Windows 실화면 사용자 승인 기록. |
| B03 데이터 / B04 경로 | 모든 공식 참조의 존재·일치·해시, 장면·끝점·목표 Pose 검증 및 기존 구간/보강 표본 검증 위반·미완료 0건. |
| B05 실행 / B06 GUI | 기구학·물리 수용 기준 및 명시적 제한 예외, 각 승인 사례의 로드·실행·전환 및 기존 표시/제어·오류 처리의 실환경 결과. |
| B07 교체 / B08 회귀 | E01 공식 사례 전용 활성 참조 0건, 기존 Core 및 통신·Windows 기능·수치·오류·성능·자원 계약 회귀 통과. 기존 독립 기준값·정상/경계/오류 테스트의 검증 의도 보존. |
| B09 재현 | 공식 카탈로그·입력·승인 경로·환경/설정·실행 방법과 검증·승인 증거의 정합. |

전체 자동 시험과 실제 Windows 확인, 유형별 사용자 승인 및 최종 사용자 확인을 기록한다. 기존 정량 수용 기준과 새 기능의 수용 조건은 시험 전에 확정한다. 실패·미실행·제한·미승인 사례를 명시하고 모든 완료 관문을 충족했을 때 최종 PASS로 판정한다.

## 범위 밖

- Classical Baseline의 IK·플래너 선정/구현·경로 후처리·궤적 생성 알고리즘과 성능 비교 실행.
- Core 계산 알고리즘·기존 충돌 정책·원본 Menagerie 자산·물리/구동 설정·공개 수치 계약 변경 및 별도 물리·충돌 엔진 도입.
- Base 충돌 전용 유형, 동적 장애물, 파지·접촉 조작, 다중 로봇, 실물 제어, GPU 계산 및 외부 Benchmark 데이터셋 직접 복제.
