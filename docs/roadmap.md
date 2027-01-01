# MotionLab Core — 로드맵

> **문서 상태** — 확정  
> **갱신일** — 2027-01-01\
> **근거** — `MOTIONLAB-PROJECT-BRIEF.md` §6–7, 2026-12-13 3단계 로드맵 및 단계당 단일 기능 구성 승인, [1단계 검증·수렴 기록](../specs/001-core-foundation/progress.md), 최종 E01 v6 발행 기록, [2단계 두 모드 통합 시험](../specs/002-benchmark-path-execution/phase-8-revalidation.md#t047-두-모드-통합-시험), [2단계 검증·수렴 기록](../specs/002-benchmark-path-execution/progress.md), [3단계 완료 검증 보고서](../specs/003-windows-integration/validation/completion-report.md), 2026-12-18 4단계 `core-optimization` 구성 승인, [4단계 완료 보고](../specs/004-core-optimization/validation/completion-report.md), 2026-12-19 4단계 완료 반영 승인, 2026-12-21 첨부 `MotionLab-Benchmark-Case-Generation-Specification.md` 및 사용자 승인, [5단계 완료 보고](../specs/005-benchmark-case-generation/validation/completion-report.md), 2026-12-31 사용자 결정

## 단계

DocFlow 문서와 Spec Kit 헌법을 1단계 착수 조건으로 둔다. 3단계에서 Core와 Windows 연동의 통합 완료를 검증하고 4단계에서 Core 최적화와 전체 회귀·성능 검증을 수행한다. 5단계에서 Classical Baseline 착수에 앞서 MotionLab의 공식 공통 Benchmark를 구축한다.

| 단계 | 목표 | 포함 기능 | 선행 조건 | 완료 기준 | 진행 상태 |
| --- | --- | --- | --- | --- | --- |
| 1. Core 기반 및 검증 | 모델·장면·시뮬레이션과 공통 수학·데이터 기반을 마련한다. 관절 상태·구동 입력·외력, 기구학·동역학, 충돌·거리·구간 검사와 실행 기록을 지원한다. | `core-foundation` (Core 기반 및 검증) | DocFlow 문서와 Spec Kit 헌법 준비 | GUI 없이 초기화·step·reset과 필수 계산을 실행한다. 독립 기준값 및 정상·경계·오류 사례로 검증한다. 상태·장면 데이터 계약과 Benchmark에 적용할 충돌 정책을 확정하고, [NFR-002](requirements.md)에 따라 실행 기록을 확인한다. | 완료 |
| 2. Benchmark 및 경로 실행 | 승인된 E01 v6 자산을 변환·재검증한다. 검증용 관절 경로를 확보해 기구학적 재생과 물리 기반 실행을 각각 검증한다. | `benchmark-path-execution` (Benchmark 및 경로 실행) | 1단계의 공통 데이터 형식과 충돌 정책 | 사용한 Benchmark 자산의 재검증 결과를 기록하고 [FR-006](requirements.md)의 추적 기준을 충족하는지 확인한다. 재생 입력·결과 계약을 확정한다. 확보한 경로를 해당 계약에 따라 사용해 기구학적 재생의 상태·충돌 판정과 물리 기반 실행의 실제 상태·추종 오차·접촉 결과를 각각 확인한다. | 완료 |
| 3. Windows 연동 및 완료 검증 | Ubuntu–Windows 통신과 Windows 모델 로딩·렌더링·화면 조작을 구현한다. 통합 시험으로 1~3단계의 완료 기준 충족 여부를 확인한다. | `windows-integration` (Windows 연동 및 완료 검증) | 1단계에서 확정한 상태·장면 데이터 계약, 2단계에서 확정한 재생 입력·결과 계약과 검증한 두 실행 모드 | 실제 Windows 앱에서 Core 명령·상태·표시의 일치, 카메라·관절 조작, 두 실행 모드, 오류·종료 처리를 확인한다. 1~3단계에 해당하는 [프로젝트 성공 기준](project-overview.md#프로젝트-성공-기준)을 실제 시험 결과와 Windows 사용자 확인으로 충족한다. | 완료 |
| 4. Core 계산 및 검증 최적화 | 공통 계산·검증 처리의 효율성을 개선한다. | `core-optimization` (Core 계산 및 검증 최적화) | 1~3단계 완료 및 E11 통합 최적화 검증 완료 | 최적화를 공식 Core에 반영하고 기존 정확성·기능·공개 계약을 충족한다. Ubuntu·Benchmark·Windows 회귀 시험 및 [Core 최적화의 추가 성공 기준](project-overview.md#core-최적화의-추가-성공-기준)에 따른 승인된 성능 수용 기준을 통과한다. | 완료 |
| 5. Benchmark 제작 및 실행 통합 | Core와 향후 Classical Baseline의 성능 검증·비교에 사용할 공식 공통 Benchmark를 구축한다. | `benchmark-case-generation` (Benchmark 제작 및 실행 통합) | 1~4단계 완료, 기존 Core·재생·Windows 공유 계약 | [FR-007](requirements.md)의 10개 유형·유형별 2~3개 승인 사례를 확보하고 [FR-008](requirements.md)의 참조 경로·실행 검증 및 [FR-009](requirements.md)의 선택·실행 통합 기준을 충족한다. 유형별로 Windows 실화면 검토와 사용자 승인을 완료하고 E01 공식 사례 교체, 전체 headless·Windows 회귀 및 최종 사용자 확인을 통과한다. | 완료 |

## 의존성과 위험

- **공유 계약** — 단계별 선행 결정의 담당·시점과 확정된 계약의 정의 위치는 [아키텍처의 공유 계약 표](architecture.md#위험과-미결정)를 따른다.
- **2단계 재생용 관절 경로 — 해소**. 원본 E01 v6 발행본에 공개 재생 경로가 없어, 시작–목표 직접 구간과 사용자가 승인한 수작업 경로로 두 실행 모드를 검증했다. 결과는 [2단계 재검증 기록](../specs/002-benchmark-path-execution/phase-8-revalidation.md)에 있다.
- **Windows 실환경 — 해소**. WSL2 Ubuntu와 Windows 11에서 로컬 TCP 연결, 기본 모델 로딩, OpenGL 창 렌더링을 확인했다. 최종 Windows 자동 시험 23개와 사용자 확인 11개가 모두 통과했다. 사용자 확인에는 실제 화면 조작, 두 실행 모드, 단절·재연결이 포함된다. [실환경 확인](../specs/003-windows-integration/validation/windows-environment.md), [Windows 사용자 확인](../specs/003-windows-integration/validation/windows-checklist.md), [최종 검증 기록](../specs/003-windows-integration/progress.md).
- **Core 최적화** — E11 통합 실험에서 충돌 결과 처리, 회전 행렬 검증, 내부 Pose 오차 계산의 개선 효과와 기존 기능의 동등성을 확인했다. 4단계에서 세 기술을 공식 Core에 반영하고 공개 계약 보존 제약 [CON-005](requirements.md) 아래 회귀·성능 검증을 통과했다([4단계 완료 보고](../specs/004-core-optimization/validation/completion-report.md)). 공식 Benchmark로 다시 측정해도 성능 수용 기준을 충족했다([재측정 기록](../specs/004-core-optimization/validation/official-benchmark.md)). 사전 실험의 결론은 [사전 실험 결론](../specs/004-core-optimization/validation/preliminary-experiments.md)에 있다.
- **5단계 제작 및 승인 — 해소**. 10개 유형의 29개 사례를 유형별 실화면 검토로 승인하고, 전체 회귀 시험과 최종 사용자 확인을 통과했다. [5단계 완료 보고](../specs/005-benchmark-case-generation/validation/completion-report.md).
- **E01 자산 제거 — 해소**. 공식 카탈로그와 활성 실행 참조를 교체하고 [DEC-006](decisions.md#dec-006--폐기한-benchmark-자산은-git-이력으로만-보관)에 따라 변환 자산과 전용 도구·시험을 제거했다. 제거 뒤 Ubuntu·Windows 회귀 시험을 통과했다([5단계 완료 보고 §6](../specs/005-benchmark-case-generation/validation/completion-report.md)).

## 미결정

- 단계·기능 구성에 관한 미결정은 없다.
