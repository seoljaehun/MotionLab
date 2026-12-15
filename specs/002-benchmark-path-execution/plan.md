# Implementation Plan: Benchmark 및 경로 실행 (benchmark-path-execution)

**Branch**: `002-benchmark-path-execution` | **Date**: 2026-12-14 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-benchmark-path-execution/spec.md`

**Note**: This template is filled in by the `$speckit-plan` command; its definition describes the execution workflow.

## Summary

승인된 E01 v6(`E1-fixture-v6.0`)의 DEV 성능 사례 20개와 기능 사례 16개를 공개 필드만 읽어 MotionLab 장면 정의로 변환하고,
1단계 Core와 충돌 정책 `collision-policy/1`로 재검증해 사례별 추적 기록을 남긴다(`benchmark/`). Core에는 경로(관절 waypoint와 선택적
시간)를 받아 시간표를 만들고, 기구학적 재생(표본별 직접 적용·판정)과 물리 기반 실행(매 step 참조 갱신, 원본 위치 액추에이터, 접촉
감시)을 하는 `PathExecution`과 실행 기록을 더한다. 재생 입력·결과 형식은 1단계 데이터 형식을 확장해 한 곳에 정의하고 3단계에 넘긴다.
근거는 [research.md](research.md)에 있다.

## Technical Context

**Language/Version**: Python 3.14.8 (motionlab conda 환경, `docs/requirements.md CON-001`, 1단계와 같음)

**Primary Dependencies**: MuJoCo 3.17.0, NumPy 2.4.6, SciPy 1.18.1, PyYAML 6.0.3, psutil 7.2.2. 새 의존성 없음
(Benchmark 판독은 표준 라이브러리 `json`·`hashlib`, `docs/architecture.md §외부 의존성과 저장소 구조`)

**Storage**: 파일 — 입력은 YAML(경로, 재생 실행 설정, 변환 장면, 사례 목록), Benchmark 원본 JSON(읽기 전용). 출력은 1단계 형식 실행 기록과
CSV(`samples.csv`, `timeseries.csv`, `contacts.csv`, `revalidation.csv`)

**Testing**: pytest 9.0.2. 기대값은 원본 기대 결과, 해석적 fixture, 사용자 승인 기록에서 얻는다(research R14)

**Target Platform**: WSL2 Ubuntu 24.04, CPU (`docs/requirements.md CON-001`)

**Project Type**: library + CLI(`python -m motionlab_core.replay_run`, `python -m motionlab_benchmark.convert|revalidate`)

**Performance Goals**: 합격 기준 없음. 실행 시간·CPU·메모리를 기록하고 기준선으로 남긴다(1단계와 같음, spec Assumptions)

**Constraints**: Benchmark 원본·Menagerie 원본 읽기 전용(`docs/requirements.md CON-002`, `CON-004`), 공개 필드만 판독(research R1),
1단계 충돌 정책·물리 값 그대로(`docs/decisions.md DEC-004`), `core`는 `benchmark`를 import하지 않음(research R15), 자동 경로 생성 없음

**Scale/Scope**: 사례 36개, 정상 재생 경로 3개 이상(장면 3개 이상), 기구학적 재생 경로당 표본 수백~수천 개, 물리 기반 실행 경로당
수천 step(예: 경로 3 s + 마무리 2 s = 2500 step)

**정량 값**: 최종 도달 허용차, 마무리 구간, 기본 관절 속도, 구간 최소 시간, 기록 간격, 정상 경로 최소 여유, 반복 수는 research R13에 있다.
설계를 막지 않아 plan에서는 제안으로 두었고, 시험 실행 전인 2026-12-14 사용자 승인으로 확정했다(헌법 III, tasks T004).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | 관문 (헌법 §개발 워크플로와 품질 관문) | 설계 전 | 설계 후 | 근거 |
| --- | --- | --- | --- | --- |
| 1 | docflow 항목을 경로+ID로 참조하고 `미결정`을 임의로 채우지 않음 (I) | PASS | PASS | 정량 값은 제안으로 두었다가 시험 전 사용자 승인으로 확정(R13, 2026-12-14). 재생 계약은 이 기능에 맡겨진 미결정(`docs/architecture.md §위험과 미결정`) |
| 2 | 원본 Menagerie·Benchmark 자산 수정 없음 (II) | PASS | PASS | 공개 필드 투영·SHA-256 대조(R1), 변환 결과는 `benchmark/e01_v6/`에 별도 저장, 원본 전후 해시 비교(benchmark-trace) |
| 3 | 독립 기준값, 정상·경계·오류 사례, 시험 전 확정 허용차 (III) | PASS | PASS | 원본 기대 결과·해석적 fixture·사용자 승인(R14). Core 결과를 기대값으로 저장하지 않음(R3). 허용차는 승인 후 시험 |
| 4 | Core가 GUI·Visualization에 의존하지 않고 headless 시험 가능 (IV) | PASS | PASS | 새 코드는 `core/`(재생)와 `benchmark/`(판독·변환)로 나누고 `benchmark → core` 방향만 허용(R15). 두 모드 별도 경로(R8, R9) |
| 5 | 공통 계약 한 곳 정의, 필요한 공유 계약 확정 (V) | PASS | PASS | 재생 입력·결과는 [data-model.md](data-model.md) + `contracts.py` 한 곳(R11). 1단계 계약은 확장만 함. 조정 값은 `configs/` 한 곳 |
| 6 | 실행 기록 항목 포함 (VI) | PASS | PASS | [replay-config-and-records](contracts/replay-config-and-records.md), 1단계 기록 방식 재사용, 경로·시간표·출처 기록(R12) |
| 7 | 오류 구분과 자원 정리 설계 (VII) | PASS | PASS | 새 code `INVALID_PATH`·`INVALID_TIMING`·`INVALID_START_STATE`, 중단 사유 구분, 중단·미완료는 유효·합격 아님, 실행 스레드는 reset·close에서 정리(R10) |

위반 없음.

## Project Structure

### Documentation (this feature)

```text
specs/002-benchmark-path-execution/
├── plan.md              # 이 문서
├── research.md          # Phase 0
├── data-model.md        # Phase 1 — 재생 입력과 결과 계약의 문서 정본, Benchmark 추적 기록
├── quickstart.md        # Phase 1 — 검증 실행 안내
├── contracts/           # Phase 1
│   ├── replay-api.md
│   ├── path-format.md
│   ├── replay-config-and-records.md
│   └── benchmark-trace.md
├── checklists/
├── progress.md
└── tasks.md             # $speckit-tasks 산출물
```

### Source Code (repository root)

주석의 `C01`–`C12`, `B01`은 `docs/architecture.md §구성요소`의 구성요소 ID다.

```text
pyproject.toml                       # pytest pythonpath에 benchmark 추가

core/motionlab_core/
├── contracts.py                     # C09 재생 입력·결과 타입 추가(JointPath, Timetable, 결과, enum)
├── errors.py                        # ErrorCode에 INVALID_PATH, INVALID_TIMING, INVALID_START_STATE 추가
├── paths.py                         # 새 파일 — 경로 파일 읽기·검증, 시간표 규칙, 참조 보간 (C07, C10)
├── replay.py                        # 새 파일 — PathExecution, 기구학적 재생·물리 기반 실행 tick, 실행 제어 (C01, C07, C08)
├── simulation.py                    # new_execution, active_execution, 실행 중 상태 변경 차단, reset·close 정리
├── replay_run.py                    # 새 파일 — 재생 실행 설정, execute_replay, 기록 파일, CLI (C12)
├── recording.py                     # 1단계 RunRecorder를 경로 실행 열·파일까지 쓸 수 있게 확장(기존 열 유지)

benchmark/
├── motionlab_benchmark/             # 새 패키지 — B01 판독·변환·재검증 (core만 import)
│   ├── __init__.py
│   ├── source.py                    # manifest·원본 SHA-256 대조, 공개 필드 투영, 금지 키 검사 (R1)
│   ├── convert.py                   # E1-C0-scene/1 → 장면 정의, 형상 대조, cases.yaml (R2), CLI
│   └── revalidate.py                # 재검증·비교·용도 분류, revalidation.csv·report (R3), CLI
└── e01_v6/                          # 변환 결과·추적 기록·경로 (benchmark-trace.md)

configs/
├── validation/tolerances.yaml       # replay 절 추가(승인 값, R13)
└── replay/kinematic-example.yaml, replay/physics-example.yaml

tests/
├── fixtures/paths/, fixtures/replay/, fixtures/benchmark/   # 해석적 경로·설정, 합성한 공개 형식 원본 샘플
├── unit/                            # paths(형식·시간표·보간), benchmark source·convert 규칙
└── integration/                     # 기구학적 재생, 물리 기반 실행, 실행 제어, 기록·CLI, 재검증, Benchmark 경로 재생, 원본 판독(원본 있을 때)

baseline/benchmark-path-execution/   # 성능 기준선 기록
```

**Structure Decision**: 경로 실행은 Core 책임(`C01`, `C07`, `C08`, `C09`, `C12`)이라 `core/motionlab_core/`에 모듈을 더한다. Benchmark 판독·변환은
`B01` 책임이라 `benchmark/motionlab_benchmark/`에 두고 Core에만 의존한다(`docs/requirements.md FR-001`, research R15). `visualization/`은
3단계 몫이라 만들지 않는다.

## 설계 요약

- **Benchmark**: manifest SHA-256과 원본 파일 SHA-256 대조 → 공개 필드 투영(금지 키 검사) → 장면·관절 상태 1:1 변환(수치 변환 없음),
  베이스 원통·로봇 형상 대조 → 재검증(시작·목표·직접 구간, 기능 사례별 항목) → 원본 기대와 비교(`MATCH`·`MISMATCH`·`EXCLUDED`·`INCOMPLETE`)
  → 용도 분류. 불일치는 시험에서 제외하고 보고(R1–R3).
- **경로**: 시간 정보가 없으면 `constant_joint_speed` 규칙, 참조는 관절 공간 선형 보간(1단계 구간 검사와 같은 곡선)(R6).
- **기구학적 재생**: 구간마다 1단계 표본 규칙, 공유 끝점 1회, 표본별 직접 적용·TCP·단일 상태 판정, 끝까지 검사, 판정 합치기(R8).
- **물리 기반 실행**: 첫 waypoint 배치 → 매 step `ref(k·dt)` 목표 → step → 접촉·비유한 감시 → `t_end + settle_s`까지. 합격 = 완료 +
  금지 접촉 0 + 최종 도달 오차 ≤ 허용차. 추종 오차는 기록만(R7, R9).
- **실행 제어**: `PathExecution` 상태기계, tick 사이에서만 제어, `advance(n)`과 백그라운드 `start()`가 같은 tick 함수를 씀(R10).
- **경로 확보**: FREE 장면 직접 구간 + 장애물 장면 2개 이상의 수작업 경로(사용자 승인), 기대 충돌은 `EDGE-HIT-*` 직접 구간(R4, R5).

## docflow 반영 안내 (구현 전에는 고치지 않음)

구현과 시험이 끝난 뒤 docflow Update로 반영할 항목이다.

| docflow 위치 | 반영 내용 |
| --- | --- |
| `docs/architecture.md §위험과 미결정` 재생 입력과 결과 | 계약 세부 상태를 확정으로, 정의 위치를 [data-model.md](data-model.md)·`core/motionlab_core/contracts.py`·[path-format](contracts/path-format.md)로 |
| `docs/requirements.md §미결정` 정량 수용 기준 | 이 기능 몫(물리 추종·접촉 합격 조건, 반복 수)은 spec FR-019와 research R13(승인 후)으로 확정 |
| `docs/roadmap.md §의존성과 위험` 재생용 관절 경로 | 확보 방식(직접 구간 + 승인된 수작업 경로)과 경로 위치 `benchmark/e01_v6/paths/` |
| `docs/roadmap.md §단계` 2단계 진행 상태 | 두 모드의 실제 시험 결과 확보 후 완료 |

## Complexity Tracking

Constitution Check 위반이 없어 기록할 항목이 없다.
