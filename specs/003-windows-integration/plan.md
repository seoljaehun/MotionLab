# Implementation Plan: Windows 연동 및 완료 검증 (windows-integration)

**Branch**: `003-windows-integration` | **Date**: 2026-12-15 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-windows-integration/spec.md`

## Summary

Ubuntu Core에 로컬 TCP 서비스(`C11`)를 더하고, Windows 네이티브 앱(`V01`)이 연결해 같은 모델·장면·상태를 보여 주고 조작한다. Core가 모든 상태와
판정을 소유하고, 앱은 명령을 보내고 받은 상태를 그린다. 로봇 모델은 Core가 컴파일한 것을 연결할 때 한 번 보내고, 장면·장애물·상태는 작은 메시지로
보낸다. 경로 실행은 2단계의 실행기를 그대로 쓰되 1배속 진행을 더한다. 단절되면 Core가 실행을 일시정지한다. 마지막에 실제 Windows에서 자동 시험과
사용자 확인으로 프로젝트 성공 기준을 검증한다. 근거는 [research.md](research.md)에 있다.

## Technical Context

**Language/Version**: Python 3.14.8 (Ubuntu motionlab conda 환경과 Windows venv, `docs/requirements.md CON-001`)

**Primary Dependencies**: Ubuntu — MuJoCo 3.17.0, NumPy 2.4.6, PyYAML 6.0.3, psutil 7.2.2(1·2단계와 같음). Windows — MuJoCo 3.17.0, NumPy 2.4.6,
PySide6 6.12.0. 통신은 표준 라이브러리와 PySide6에 든 QtNetwork. **새로 설치할 패키지 없음**(`docs/architecture.md §외부 의존성과 저장소 구조`)

**Storage**: 파일 — 서비스 설정 YAML, 앱 설정 TOML, 실행 기록은 2단계 형식 + `events.csv`. 기본 모델은 메모리로만 주고받는다

**Testing**: Ubuntu pytest 9.0.2, Windows 표준 `unittest`(pytest가 없음), 사용자 확인 절차(research R12)

**Target Platform**: Core는 WSL2 Ubuntu 24.04 CPU, 앱은 Windows 11 네이티브(`docs/requirements.md CON-001`)

**Project Type**: 로컬 서비스 + 데스크톱 앱

**Performance Goals**: 실행 중 화면 갱신 평균 초당 20회 이상, 명령 반영 0.5초 이내(spec FR-013). 경로 실행 1배속(spec FR-021)

**Constraints**: `core`는 GUI에 의존하지 않음, Windows는 판정을 다시 계산하지 않음(헌법 IV), `127.0.0.1`만 사용(spec FR-006), 1·2단계 API와 기록 파일의
의미 유지, 원본 자산 읽기 전용(`docs/requirements.md CON-002`, `CON-004`)

**Scale/Scope**: 사용자 1명, 연결 1개, 장면 38개(준비된 장면 2, Benchmark 36), 경로 15개, 기본 모델 약 36 MB, 상태 초당 30개

**정량 값**: research R10에 제안 값이 있다. 설계를 막지 않으므로 제안으로 두고, 관련 시험을 실행하기 전에 승인받는다(tasks T006).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | 관문 (헌법 §개발 워크플로와 품질 관문) | 설계 전 | 설계 후 | 근거 |
| --- | --- | --- | --- | --- |
| 1 | docflow 항목을 경로+ID로 참조하고 `미결정`을 임의로 채우지 않음 (I) | PASS | PASS | 통신 계약은 이 기능에 맡겨진 미결정(`docs/architecture.md §위험과 미결정`). 정량 값은 승인 전까지 제안(R10) |
| 2 | 원본 Menagerie·Benchmark 자산 수정 없음 (II) | PASS | PASS | 원본을 읽어 컴파일한 모델만 메모리로 보냄(R4). 편집한 장면은 저장하지 않음 |
| 3 | 독립 기준값, 정상·경계·오류 사례, 시험 전 확정 허용차 (III) | PASS | PASS | 독립 기구학 구현, 기존 경로 기대값, 가짜 상대(R12). 값은 시험 전 승인(T006) |
| 4 | Core가 GUI·Visualization에 의존하지 않고 headless 시험 가능 (IV) | PASS | PASS | 서비스는 표준 소켓만 사용(R5). 앱 없이 Ubuntu에서 시험. 앱은 판정을 계산하지 않음 |
| 5 | 공통 계약 한 곳 정의, 필요한 공유 계약 확정 (V) | PASS | PASS | `motionlab_protocol` 한 곳(R3), 문서는 [protocol.md](contracts/protocol.md). 통신 코드 작성 전에 확정하는 순서를 tasks로 둠 |
| 6 | 실행 기록 항목 포함 (VI) | PASS | PASS | 2단계 기록 재사용 + `events.csv`(R11). 동작은 설정 파일로 정함 |
| 7 | 오류 구분과 자원 정리 설계 (VII) | PASS | PASS | 통신 오류 code와 앱 연결 상태(data-model), 단절 시 일시정지, 양쪽 종료 절차(service.md, viewer.md) |

위반 없음.

## Project Structure

### Documentation (this feature)

```text
specs/003-windows-integration/
├── plan.md              # 이 문서
├── research.md          # Phase 0
├── data-model.md        # Phase 1
├── quickstart.md        # Phase 1 — 검증 실행 안내와 사용자 확인 절차
├── contracts/
│   ├── protocol.md      # Ubuntu–Windows 통신 계약의 문서 정본
│   ├── service.md       # Core API 추가, 서비스 설정·CLI·기록
│   └── viewer.md        # Windows 앱 화면과 조작
├── checklists/
├── validation/          # 구현 중 생김 — windows-environment.md, windows-checklist.md, completion-report.md
├── progress.md
└── tasks.md             # /speckit-tasks 산출물
```

### Source Code (repository root)

```text
core/
├── motionlab_protocol/              # 새 패키지 — 표준 라이브러리만. 양쪽이 import
│   ├── __init__.py
│   ├── framing.py                   # 프레임 쓰기·읽기
│   ├── messages.py                  # 버전, 메시지·명령 이름, 통신 오류 code, 필드 검증
│   └── units.py                     # 화면 단위 계수와 변환, 장애물 크기의 절반·전체 길이 변환
└── motionlab_core/
    ├── contracts.py                 # ExecutionObservation 추가
    ├── replay.py, simulation.py     # realtime_factor, observation()
    ├── replay_run.py                # ReplayRecording으로 기록 절차 분리(동작 유지)
    ├── transforms.py                # 화면 단위 계수를 motionlab_protocol.units에서 가져옴
    └── service/                     # 새 하위 패키지 — C11
        ├── config.py                # ServiceConfig
        ├── catalog.py               # 장면·경로·Benchmark 목록
        ├── base_model.py            # 기본 모델 MJB와 SHA-256
        ├── session.py               # Simulation 소유, 명령 적용, StateSnapshot
        ├── runs.py                  # 실행 시작·종료 처리, 기록, events.csv
        ├── server.py                # 소켓, 연결 확인, 상태 전송, 단절 처리
        └── __main__.py              # CLI

visualization/
├── run_viewer.py                    # 실행 진입점(sys.path에 core, visualization 추가)
└── motionlab_viewer/
    ├── settings.py                  # TOML 설정
    ├── connection.py                # 연결 상태기계(Qt 없음)
    ├── presenter.py                 # 상태 → 화면 값, 입력 → 명령, 최신 값 합치기(Qt 없음)
    ├── transport.py                 # QTcpSocket, 타이머
    ├── renderer.py                  # MuJoCo 모델·장면 그리기, TCP 표시 검사
    ├── view3d.py                    # QOpenGLWindow, 카메라
    ├── panels.py                    # 조작·표시 영역
    └── main_window.py

configs/
├── service/default.yaml
├── visualization/default.toml
└── validation/tolerances.yaml       # windows 절 추가

tests/
├── _service_fixture.py              # 시험용 서버 실행, 가짜 앱·가짜 Core
├── unit/                            # 프로토콜, 설정, 목록, 앱의 Qt 없는 부분
├── integration/                     # 1배속, 세션, 서버, 단절, 기록
└── windows/                         # win_*.py, run.py — 실제 Windows에서만 실행
```

**Structure Decision**: 서비스는 Core 책임(`C11`)이라 `core/motionlab_core/service/`에 둔다. 양쪽이 쓰는 통신 정의는 Core 전체 의존성 없이 import할 수 있도록
`core/motionlab_protocol/`로 나눈다. 앱은 `V01`의 상위 위치인 `visualization/`에 두고 `motionlab_protocol`만 import한다. 의존 방향은
`visualization → motionlab_protocol ← motionlab_core`이며 `motionlab_core`와 `motionlab_protocol`은 `visualization`을 import하지 않는다.

## 설계 요약

- **연결**: 앱이 `127.0.0.1`의 Core에 연결해 버전·모델을 확인하고, 필요하면 기본 모델을 받아 읽은 뒤 현재 장면·결과·상태를 받는다(R2–R4, protocol.md).
- **명령**: 세션이 하나씩 검증·적용하고 적용 또는 거절을 응답한다. 오류 code는 1·2단계 것을 그대로 쓴다.
- **상태**: 실행 중에는 같은 tick의 값 묶음으로 초당 30번까지 보내고 최신 값만 유지한다(R5, R6).
- **장면 편집**: 바뀐 장애물로 장면을 전환하고 관절각을 다시 적용한다. 앱은 장면 정의로 장애물만 다시 그린다(R4, R9).
- **경로 실행**: 2단계 실행기를 1배속으로 돌리고 2단계 형식으로 기록한다(R6, R11).
- **실행 시작**: 물리 기반 실행은 시뮬레이션을 초기화한 뒤 시작해 GUI 없는 실행과 기록 시간이 같게 한다(R6).
- **단절**: 생존 신호로 감지하고, Core는 일시정지, 앱은 끊김 표시와 자동 재연결을 한다(R8).
- **렌더링**: 그림자와 반사를 끄고, 새 상태나 카메라 변경이 있을 때만 그린다(R7).
- **구현 순서**: 통신 계약 코드 → 그 계약으로 실제 Windows 창·연결 확인 → 사용자 스토리 순서(헌법 V). 실환경 확인이 실패하면 멈추고 보고한다(spec Assumptions).

## docflow 반영 안내 (구현 전에는 고치지 않음)

구현과 시험이 끝난 뒤 docflow Update로 반영할 항목이다.

| docflow 위치 | 반영 내용 |
| --- | --- |
| `docs/architecture.md §위험과 미결정` Ubuntu–Windows 통신 | 계약 세부 상태를 확정으로, 정의 위치를 [protocol.md](contracts/protocol.md)와 `core/motionlab_protocol/`로 |
| `docs/architecture.md §위험과 미결정` 마지막 문장(모델 로딩·렌더링 조건) | 확인 결과와 채택한 방식(컴파일한 기본 모델 전송) |
| `docs/requirements.md §미결정` 정량 수용 기준 | 이 기능 몫은 spec FR-013과 research R10(승인 후)으로 확정 |
| `docs/roadmap.md §단계` 3단계 진행 상태, `§의존성과 위험` Windows 실환경 | 완료 검증 뒤 완료로, 위험 해소 근거 |

## Complexity Tracking

Constitution Check 위반이 없어 기록할 항목이 없다.
