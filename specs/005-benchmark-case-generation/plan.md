# Implementation Plan: Benchmark 제작 및 실행 통합 (benchmark-case-generation)

**Branch**: `005-benchmark-case-generation` | **Date**: 2026-12-21 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/005-benchmark-case-generation/spec.md`

## Summary

10개 유형·20~30개 사례의 MotionLab 공식 공통 Benchmark를 만든다. 오프라인 제작 도구(`benchmark/motionlab_casegen/`)가 끝점과
직접 연결을 Core로 판정하고, 의도한 위반이면 OMPL 2.0.2 RRT-Connect → PRM을 시도별 새 프로세스·고정 seed로 실행한다. 찾은 경로는
Core 구간 검사와 독립된 절반 간격 조밀 검증, 저장 후 재로딩 재검증, 기구학·물리 실행으로 확인한다([research R4–R8](research.md)).
공식 자산은 YAML 카탈로그·검토 목록과 기존 장면·경로 형식으로 두고, Core 쪽 새 모듈이 파일만 읽어 검증·로드하며 Pose 기반 공통
입력과 참조 자료를 분리한다(R9–R11). 서비스·Viewer는 기존 `select_scene`·`start` 명령으로 사례를 선택·실행하고, 통신 프로토콜 2가
유형·사례 목록과 목표 마커·표시 색을 전달한다(R12). 유형 01부터 10까지 순서대로 제작하고 유형마다 사용자 실화면 승인에서 멈춘다.
전체 승인 뒤 E01 활성 참조를 교체하고(R13) 전체 Ubuntu·Windows 회귀로 마친다.

## Technical Context

**Language/Version**: Python 3.14.8 (Ubuntu conda env `motionlab`), Windows Viewer venv(기존). `docs/requirements.md CON-001`

**Primary Dependencies**: 기존 MuJoCo 3.17.0, NumPy 2.4.6, PyYAML. 새 의존성: OMPL 2.0.2(conda-forge, 오프라인 제작 도구 전용,
`docs/architecture.md §외부 의존성과 저장소 구조`에 이미 명시, 설치 완료 확인). Windows 쪽 새 의존성 없음

**Storage**: 파일. 공식 자산 `benchmark/`(Git 추적), 임시 후보·시도 `experiment/benchmark-generation/`(Git 미추적), 실행 기록 `runs/`
(Git 무시), 검증·승인 보고 `benchmark/validation/`과 `specs/005-benchmark-case-generation/validation/`

**Testing**: pytest(Ubuntu headless 전체), Windows 시험(`tests/windows/run.py`), 공식 사례 재검증(`motionlab_casegen revalidate-catalog`)

**Target Platform**: WSL2 Ubuntu 24.04(제작·검증·Core), Windows 11(Viewer 검토·회귀)

**Project Type**: Python 라이브러리 + CLI + Windows 데스크톱 앱(기존 구조) + 오프라인 제작 도구

**Performance Goals**: 사례당 탐색 상한 330 s(spec FR-009). Windows 표시 기준은 기존(`configs/validation/tolerances.yaml` `windows`)

**Constraints**: 기존 Core 계약·충돌 정책·허용차·물리 설정 변경 0(`docs/requirements.md CON-006`, 헌법 II·IX), OMPL은 제작 도구에서만,
배속·seek 범위 밖(spec Clarifications), E01 자산·도구 보존(활성 참조만 제거)

**Scale/Scope**: 공식 사례 20~30개(장면·경로 파일 각 사례 2~3개), 새 패키지 1개, Core 새 모듈 1개, 서비스·통신·Viewer 수정, 프로토콜
버전 2, E01 활성 참조 약 10개 파일 교체

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | 관문 | 설계 전 | 설계 후 | 근거 |
| --- | --- | --- | --- | --- |
| 1 | docflow 항목을 경로+ID로 참조, `미결정` 임의 결정 없음(I) | PASS | PASS | spec·plan이 경로+ID로 참조. 이 기능 몫의 미결정(카탈로그·선택·로드 계약)은 R9–R12와 contracts에서 정함. 수용 기준 두 개는 2026-12-21 사용자 결정(R14) |
| 2 | 원본 Menagerie·Benchmark 자산 무변경(II) | PASS | PASS | 새 자산은 `benchmark/` 새 위치. `benchmark/e01_v6/`·`motionlab_benchmark/` 내용 변경 0, 비활성 표시는 새 README로(R13). 시험 세션 자산 해시 검사 유지 |
| 3 | 독립 기준값, 정상·경계·오류, 사전 확정 허용차(III) | PASS | PASS | 도구 시험 기대값은 해석 장면에서 손으로 구함(R15). 공식 사례 기록은 회귀 자료로만 씀. 기존 허용차 그대로. 새 수용 기준(R14: 최소 여유 0.02 m 예외 없음, 대표 회피 사례 범위)은 사례 제작 전에 사용자가 확정 |
| 4 | Core GUI 비의존, headless(IV) | PASS | PASS | 카탈로그 모듈·도구 모두 headless. 물리 step·시간표 규칙 불변(R7) |
| 5 | 공통 계약 한 곳 정의, 공유 계약 확정(V) | PASS | PASS | 카탈로그 형식·검증은 `benchmark_catalog.py` 한 곳(R11), 통신은 `motionlab_protocol` 한 곳(R12). 공유 계약(카탈로그·선택·로드)은 사례 제작 전 Phase에서 확정 |
| 6 | 실행 기록 항목 설계(VI) | PASS | PASS | `validation.yaml` 항목(data-model §CaseValidation), seed 고정·기록(R5) |
| 7 | 오류 구분, 자원 정리, 입력 불변성·반환 독립성(VII) | PASS | PASS | 탐색 결과 5분류·`UNRESOLVED`, 카탈로그 오류 항목 유지, 시도별 프로세스 종료·시간 감시(R5), 로드 전 이전 실행 정리(contracts/catalog-protocol.md) |
| 8 | 내부 처리 변경의 보존 계약·회귀(VIII) | 해당 없음 | 해당 없음 | Core 내부 최적화 없음. 기존 시험 전체 회귀는 FR-038로 수행 |
| 9 | Benchmark 제작·교체: Core 계약 보존, 도구 의존 분리, 생성 기록, 독립 추가 검증, 승인 전 미등록(IX) | PASS | PASS | R3(정적·동적 분리 시험), R5·R6, data-model 상태 전이(승인 전 카탈로그 등록 불가, 해시로 승인 고정) |

## Project Structure

### Documentation (this feature)

```text
specs/005-benchmark-case-generation/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── catalog-format.md     # 카탈로그·검토 목록·유형 파일, 서비스 설정 benchmark 절
│   ├── catalog-protocol.md   # 통신 프로토콜 2 변경분과 화면 항목
│   └── casegen-cli.md        # 제작·검증 도구 명령
├── checklists/
├── validation/               # e01-inventory.md, windows-checklist.md, completion-report.md (구현 중 작성)
├── progress.md
└── tasks.md                  # $speckit-tasks 출력
```

### Source Code (repository root)

```text
benchmark/
├── catalog.yaml, review.yaml, types.yaml, README.md      # 새 공식 자산
├── scenes/                                               # 새 사례 장면
├── cases/<type_id>/<case_id>/                            # 사례별 경로·검증·승인
├── validation/                                           # 유형별 검토 보고
├── motionlab_casegen/                                    # 새 오프라인 제작 도구(OMPL은 planning.py에서만)
│   ├── __main__.py, candidate.py, endpoints.py, direct.py, planning.py, attempt.py,
│   ├── dense.py, shortcut.py, timing.py, execute.py, metrics.py, records.py, review.py
├── e01_v6/                                               # 과거 증거(내용 그대로, README.md 추가)
└── motionlab_benchmark/                                  # 과거 도구(그대로)

core/motionlab_core/
├── benchmark_catalog.py         # 새: 카탈로그 읽기·검증, 공통 입력/참조 분리
├── contracts.py                 # ProvenanceKind.BENCHMARK_GENERATED
├── paths.py                     # trace_ref 사례 ID 검사 확장
└── service/{catalog.py, config.py, session.py}           # E01 읽기 제거, 새 카탈로그·show_review·scene 메시지 필드
core/motionlab_protocol/messages.py                         # 프로토콜 2
visualization/motionlab_viewer/{panels.py, presenter.py, renderer.py}   # 유형·사례 선택, 목표 마커, 표시 색
configs/service/{default.yaml, review.yaml}

tests/
├── fixtures/benchmark-gen/      # 해석 기준 장면·후보, 시험 카탈로그
├── unit/test_casegen_*.py, test_benchmark_catalog.py, test_e01_active_refs.py, test_dependency_direction.py(확장)
├── integration/test_casegen_*.py, test_benchmark_catalog.py, test_benchmark_official.py, test_service_benchmark.py
├── integration/test_replay_*.py # E01 경로 입력을 새 공식 자산·독립 최소 입력으로 교체
└── windows/win_benchmark.py     # 사례 선택·로드·실행·전환·오류
```

**Structure Decision**: 기존 저장소 구조(`docs/architecture.md §외부 의존성과 저장소 구조`)를 유지하고, 제작 도구는 `benchmark/` 아래 새
패키지로, 공식 자산 읽기는 Core 모듈로 둔다. 제작 도구만 OMPL에 의존한다.

## 구현 순서

1. **기준선·환경**: 착수 시험 기준선, `env-check`, E01 활성 참조 목록(R13).
2. **공통 기반**(사례 제작 전): 경로 출처 확장, 카탈로그 모듈·형식, 제작 도구(직접 연결·탐색·조밀 검증·시간표·실행·기록), 서비스·
   프로토콜 2·Viewer 선택·로드, 의존 분리 시험. 이 단계에서 카탈로그·선택·로드 공유 계약을 확정하고 docflow 반영을 안내한다.
3. **유형 01–10**: 유형마다 후보 2~3개 제작 → 자동 검증 → 물리 확정 → 검토 목록 → 유형 검토 보고 → Windows 제공 → **사용자 결정에서
   멈춤** → 기록·재검증 → 다음 유형.
4. **전환**: 공식 카탈로그 확정, E01 활성 참조 교체, 서비스 기본 설정 전환, 폐기 참조 검사.
5. **회귀·완료**: 전체 Ubuntu·Windows 회귀, 공식 사례 재검증, 최종 사용자 확인, 완료 보고.

## 이전 단계 계약 변경과 docflow 반영

이 기능이 바꾸거나 더하는 이전 단계 계약이다(analyze M5). 모두 `docs/architecture.md §위험과 미결정`의 5단계 행("공식 Benchmark 카탈로그
및 선택·로드", 이 기능 몫)에 속한다. 이전 단계 계약 문서(`specs/001`–`004`)는 고치지 않고 이 기능의 contracts가 변경분의 정본이다.
Phase 2가 끝나면(tasks T018) 확정 내용을 impact.md 형식으로 보고하고 docflow Update를 안내한다. docflow 문서는 직접 고치지 않는다.

| 변경 | 이전 정본 | 새 정본 | 영향받는 docflow 절 |
| --- | --- | --- | --- |
| 경로 출처 `kind: benchmark_generated`, `trace_ref`의 `<type>/<case>` 사례 ID | `specs/002-benchmark-path-execution/contracts/path-format.md`, data-model §PathProvenance | [contracts/catalog-format.md](contracts/catalog-format.md) §참조 경로 | `docs/architecture.md §위험과 미결정` 공유 계약 표(재생 입력 계약 정의 위치에 5단계 확장 추가) |
| 통신 프로토콜 1 → 2(`welcome.catalog.benchmark`, `scene.case`, `scene.appearance`, E01 필드 제거) | `specs/003-windows-integration/contracts/protocol.md` | [contracts/catalog-protocol.md](contracts/catalog-protocol.md) | `§위험과 미결정` 통신 계약 행과 5단계 행, `§데이터·제어 흐름` |
| 서비스 설정 `benchmark` 절(`catalog`, `review`, `show_review`, 이전 키 거부) | `specs/003-windows-integration/contracts/service.md` | [contracts/catalog-format.md](contracts/catalog-format.md) §서비스 설정 | `§위험과 미결정` 5단계 행 |
| Viewer 화면(유형·사례 선택, 목표 마커, 표시 색, E01 비교 상태 제거) | `specs/003-windows-integration/contracts/viewer.md` | [contracts/catalog-protocol.md](contracts/catalog-protocol.md) §화면 | `§구성요소` V01(이미 반영) |
| 공식 카탈로그·검토 목록·유형·팔레트 형식 | 없음(5단계 행 "세부 미결정") | [contracts/catalog-format.md](contracts/catalog-format.md), [data-model.md](data-model.md) | `§위험과 미결정` 5단계 행 상태 `확정`과 정의 위치 |
| 저장소 구성(`benchmark/` 공식 자산, `motionlab_casegen`, `experiment/benchmark-generation/` 미추적) | `docs/architecture.md §외부 의존성과 저장소 구조` | plan §Project Structure | `§외부 의존성과 저장소 구조` |

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
| --- | --- | --- |
| 통신 프로토콜 버전 2 | 유형·사례 목록과 목표 마커·표시 색을 앱에 전달해야 함(spec FR-025, FR-030) | 프로토콜 1 유지 — 기존 `benchmark` 필드의 뜻이 바뀌어 같은 버전으로는 불일치를 감지할 수 없음 |
| 경로 출처 `benchmark_generated` 추가 | 탐색으로 만든 경로의 출처를 정확히 기록(`docs/requirements.md FR-006`) | 기존 값 사용 — 출처가 사실과 달라짐 |
