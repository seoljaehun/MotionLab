# Implementation Plan: Core 기반 및 검증 (core-foundation)

**Branch**: `001-core-foundation` | **Date**: 2026-12-13 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-core-foundation/spec.md`

**Note**: This template is filled in by the `$speckit-plan` command; its definition describes the execution workflow.

## Summary

원본 Menagerie UR5e를 바꾸지 않고 메모리에서 장면(바닥, 베이스 원통, 정적 장애물)을 합성하는 headless Python 패키지
`motionlab_core`를 만든다. 패키지는 시뮬레이션 수명주기, 관절 상태·구동·외력, 기구학·동역학, 충돌·거리·구간 판정, YAML 설정과
실행 기록을 제공한다. 진단 계산은 별도 데이터에서 수행해 실행 상태를 건드리지 않는다. 충돌 판정은 정책 대상 형상쌍 전체의
거리를 계산하고 "거리 ≤ margin이면 무효"로 판정한다. 공통 데이터 형식과 충돌 정책은 이 기능에서 확정해 2단계에 넘긴다.
근거는 [research.md](research.md)에 있다.

## Technical Context

**Language/Version**: Python 3.14.8 (motionlab conda 환경, `docs/requirements.md CON-001`)

**Primary Dependencies**: MuJoCo 3.17.0, NumPy 2.4.6, SciPy 1.18.1, PyYAML 6.0.3, psutil 7.2.2 — 모두 설치돼 있음.
새 의존성 없음(`docs/architecture.md §외부 의존성과 저장소 구조`)

**Storage**: 파일 — 입력은 YAML(장면, 실행 설정, 충돌 정책, 허용차), 출력은 실행 기록(`run.log`, CSV)

**Testing**: pytest 9.0.2. 독립 기준값은 `tests/reference/`의 별도 구현과 해석해(research R13)

**Target Platform**: WSL2 Ubuntu 24.04, CPU (`docs/requirements.md CON-001`)

**Project Type**: library + CLI(`python -m motionlab_core.run`)

**Performance Goals**: 합격 기준 없음. 실행 시간·CPU·메모리를 측정·기록해 기준선으로 넘긴다(spec FR-028, Clarifications)

**Constraints**: 원본 자산 읽기 전용(`docs/requirements.md CON-002`), 원본 물리 값 그대로 사용(research R3),
`core/`는 GUI·`visualization/`에 의존하지 않음(`docs/requirements.md FR-001`), 패키지 설치 없이 실행(research R1)

**Scale/Scope**: 로봇 1대, 충돌 형상 쌍 약 80개(장애물 수에 비례), 구간당 표본 최대 10000개

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | 관문 (헌법 §개발 워크플로와 품질 관문) | 설계 전 | 설계 후 | 근거 |
| --- | --- | --- | --- | --- |
| 1 | docflow 항목을 경로+ID로 참조하고 `미결정`을 임의로 채우지 않음 (I) | PASS | PASS | 정량 값은 사용자 승인으로 확정(research R14). 아키텍처 상수는 출처와 함께 한 곳에만 둔다 |
| 2 | 원본 Menagerie·Benchmark 자산 수정 없음 (II) | PASS | PASS | `MjSpec`으로 메모리에서 합성(R2), 시험 전후 sha256 manifest 비교. Benchmark는 쓰지 않음 |
| 3 | 독립 기준값, 정상·경계·오류 사례, 시험 전 확정 허용차 (III) | PASS | PASS | R13 독립 구현·해석해, R14 확정 허용차, spec SC-003·SC-008 |
| 4 | Core가 GUI·Visualization에 의존하지 않고 headless 시험 가능 (IV) | PASS | PASS | 의존성은 MuJoCo·NumPy·SciPy·PyYAML·psutil뿐. 진단과 실행 상태 분리(R8) |
| 5 | 공통 계약 한 곳 정의, 필요한 공유 계약 확정 (V) | PASS | PASS | `contracts.py` + [data-model.md](data-model.md), [collision-policy](contracts/collision-policy.md). 조정 값은 `configs/` 한 곳 |
| 6 | 실행 기록 항목 포함 (VI) | PASS | PASS | [run-config-and-records](contracts/run-config-and-records.md), 출력 폴더 명시 필수, 난수 미사용 |
| 7 | 오류 구분과 자원 정리 설계 (VII) | PASS | PASS | data-model §오류의 code 구분, 검사 미완료는 결과로 분리, 실행 스레드·기록 파일은 컨텍스트 매니저로 정리 |

위반 없음.

## Project Structure

### Documentation (this feature)

```text
specs/001-core-foundation/
├── plan.md              # 이 문서
├── research.md          # Phase 0
├── data-model.md        # Phase 1 — 상태·장면 데이터 형식 계약의 문서 정본
├── quickstart.md        # Phase 1 — 검증 실행 안내
├── contracts/           # Phase 1
│   ├── core-api.md
│   ├── collision-policy.md   # 충돌·유효 판정 계약(1단계 확정)
│   ├── scene-schema.md
│   └── run-config-and-records.md
├── checklists/
├── progress.md
└── tasks.md             # $speckit-tasks 산출물
```

### Source Code (repository root)

아래 주석의 `C01`–`C12`는 `docs/architecture.md §구성요소`의 구성요소 ID다.

```text
pyproject.toml                     # pytest 설정(pythonpath=core, testpaths=tests). 패키지 설치용 아님
.gitignore                         # __pycache__, .pytest_cache

core/motionlab_core/
├── __init__.py                    # 공개 API 재노출
├── contracts.py                   # C09 공통 데이터 형식, enum, 아키텍처 상수(출처 표기)
├── errors.py                      # CoreError, ErrorCode
├── validation.py                  # C10 입력 검증(차원·유한값·한계·모델·장면 일치)
├── yaml_io.py                     # 중복 키·알 수 없는 키를 거절하는 YAML 로더
├── transforms.py                  # C04 단위·Quaternion·RPY·SE(3)·Pose 오차
├── model.py                       # C02 원본 모델 읽기, ModelId, 관절·액추에이터 정보
├── scene.py                       # C03 장면 정의 검증, 장면 합성(MjSpec), SceneId
├── simulation.py                  # C01 수명주기, 실행 스레드, snapshot, 장면 전환 / C07 상태·구동·외력
├── kinematics.py                  # C05 Pose, Jacobian
├── dynamics.py                    # C06 질량 행렬, bias, 순·역동역학, 접촉력
├── collision.py                   # C08 정책, 형상쌍 분류, 상태·구간 판정
├── config.py                      # C12 실행 설정·충돌 정책·허용차 설정 읽기
├── recording.py                   # C12 RunRecorder, 환경·자원 측정, CSV·로그
└── run.py                         # CLI 진입점

configs/
├── scenes/default.yaml, scenes/three-obstacles.yaml
├── collision/default.yaml
├── validation/tolerances.yaml     # 확정 허용차(research R14) 한 곳
└── runs/example.yaml

tests/
├── conftest.py                    # 공통 fixture, --motionlab-record-dir 세션 기록
├── reference/                     # 독립 기준 구현: ref_kinematics.py(MJCF 직접 파싱), ref_geometry.py(해석해)
├── fixtures/                      # 시험용 장면·설정(정상·오류), 원본 자산 sha256 manifest
├── unit/                          # transforms, validation, yaml_io, scene 정의, config
└── integration/                   # 모델·시뮬레이션·기구학·동역학·충돌·기록·CLI·자산 보존

baseline/core-foundation/          # 성능 기준선 기록(SC-011)
```

**Structure Decision**: 단일 Python 패키지 `core/motionlab_core/`와 저장소 공통 `configs/`·`tests/`를 쓴다.
모듈은 아키텍처 구성요소 `C01`–`C10`, `C12`에 대응한다(`docs/architecture.md §구성요소`). `C11` 시각화 인터페이스와
`visualization/`, `benchmark/`는 후속 기능의 몫이라 만들지 않는다.

## 설계 요약

- **장면 합성**: 원본 `scene.xml` → `MjSpec` → base body에 베이스 원통 추가 → 정적 장애물 추가 → base–shoulder_link 접촉
  제외 → compile. 초기 관절 상태는 장면 값 또는 Home keyframe(R2, R4).
- **수명주기**: `PAUSED`·`RUNNING`·`CLOSED`, lock으로 보호한 백그라운드 실행 스레드, 상태 변경은 `PAUSED`에서만. `close()`는 스레드를
  멈추고 MuJoCo 모델·데이터 참조를 놓은 뒤 `CLOSED`가 되며, 그 뒤 `status`·`close()` 외 호출은 `INVALID_STATE`(R7, data-model §SimulationStatus).
- **진단 계산**: 요청마다 별도 `MjData`에 관절 상태를 넣어 계산하고 시뮬레이션 상태를 바꾸지 않음(R8).
- **충돌 판정**: 정책 대상 쌍 전체에 `mj_geomDistance`, `d ≤ margin` 무효, 구간은 관절 공간 선형 보간과 양 끝점 포함 표본(R5, R6).
- **프레임·부호**: World 기준 Pose·Jacobian(선속도 3행 먼저), 외력은 COM에 World wrench, SciPy 경계 변환은 두 함수에서만(R9).
- **기록**: `RunId` 폴더에 로그·설정 사본·요약 CSV 항상, 시계열은 선택. 기록 실패는 실행 실패(R12).

## docflow 반영 안내 (구현 전에는 고치지 않음)

이 기능에서 확정한 공유 계약 두 건의 정의 위치는 다음과 같다. docflow Update로 `docs/architecture.md §위험과 미결정`의
"계약 세부 상태"를 바꿀 때 이 위치를 참조한다.

| 공유 계약 | 정의 위치 |
| --- | --- |
| 상태·장면 데이터 형식 | `specs/001-core-foundation/data-model.md`, `core/motionlab_core/contracts.py` |
| 충돌·유효 판정 | `specs/001-core-foundation/contracts/collision-policy.md`, `configs/collision/default.yaml` |

`docs/requirements.md §미결정` 정량 수용 기준 중 이 기능 몫은 research R14로 확정했다. 성능 기준은 두지 않기로 했다.

## Complexity Tracking

Constitution Check 위반이 없어 기록할 항목이 없다.
