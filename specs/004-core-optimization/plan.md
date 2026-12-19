# Implementation Plan: Core 계산 및 검증 최적화 (core-optimization)

**Branch**: `004-core-optimization` | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/004-core-optimization/spec.md`

## Summary

E11이 선정한 세 내부 처리 개선을 공식 Core에 반영한다. E05(충돌 검사에서 반환할 쌍에만 결과 객체 생성)와 E06(회전 행렬 직교성의
직접 판정)은 E11 개별 패치를 해시 확인 뒤 그대로 적용한다. E08-A(물리 실행 내부 Pose 오차)는 clarify 결정에 따라 Quaternion 곱과
오차 계산식을 공개 경로와 공유하도록 새로 구현한다([research R3](research.md#r3-e08-a-공유-계산식-설계)). 공개 API·자료형·오류·
기록·설정은 바꾸지 않는다(`docs/requirements.md CON-005`). 정확성은 독립 기준 시험, 공개·내부 비트 단위 동등성 시험, 변경 전후
기능 비교, Benchmark 36사례와 실제 Windows 회귀로 확인하고, 성능은 E11과 같은 11조건 쌍별 측정(본 배치 + 독립 재확인)으로
spec FR-022의 관문을 판정한다.

## Technical Context

**Language/Version**: Python 3.14.x (Ubuntu conda env `motionlab`, Windows venv; 시험 전 실제 버전 확인. `docs/requirements.md CON-001`)

**Primary Dependencies**: MuJoCo 3.17.x, NumPy 2.4.x, SciPy (기존 그대로. 새 의존성 없음)

**Storage**: 파일. 원시 측정 기록 `runs/perf/`(Git 무시), 요약 `baseline/core-optimization/`, 판정 `specs/004-core-optimization/validation/`

**Testing**: pytest(Ubuntu headless 전체, `pyproject.toml`), Windows 시험(`tests/windows/run.py`), 비교·측정 도구 `tests/perf/`(pytest 수집 대상 아님)

**Target Platform**: WSL2 Ubuntu(Core·시험·측정), Windows 11(Viewer 회귀)

**Project Type**: Python 라이브러리 + CLI + Windows 데스크톱 앱(기존 구조)

**Performance Goals**: spec FR-022(대표 기구학·물리 p50 개선 ≥10%, 11조건 p95 악화 ≤5%, 본·재확인 모두)

**Constraints**: `docs/requirements.md CON-005`(공개 계약 보존), 허용차 완화 0, 새 설정·모드·의존성 0, 변경 파일은 `core/motionlab_core/collision.py`·`transforms.py`·`replay.py`와 시험·도구·문서

**Scale/Scope**: 소스 3개 파일 약 100줄 변경, 새 시험 3개 파일, 비교·측정 도구 1개 폴더, 측정 880쌍(본 440 + 재확인 440) 이상

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | 관문 | 설계 전 | 설계 후 | 근거 |
| --- | --- | --- | --- | --- |
| 1 | docflow 항목을 경로+ID로 참조, `미결정` 임의 결정 없음(I) | PASS | PASS | spec 머리말·FR이 경로+ID로 참조. 4단계 성능 기준은 사용자 결정(spec FR-022). Windows 추가 계측 범위는 착수 문서가 위임한 항목으로 R9에서 정함 |
| 2 | 원본 Menagerie·Benchmark 자산 무변경(II) | PASS | PASS | Benchmark 재검증은 보호 사본에서(R10). 시험 세션의 자산 해시 검사 유지 |
| 3 | 독립 기준값, 정상·경계·오류, 사전 확정 허용차(III) | PASS | PASS | 새 시험의 기대값은 해석해·`tests/reference/`·판정식 직접 구현(R5). 변경 전 출력은 기대값으로 저장하지 않고 비교 도구에서만 씀(R6). 성능 기준은 측정 전에 확정(spec FR-022) |
| 4 | Core가 GUI 비의존, headless 시험(IV) | PASS | PASS | 변경은 `core/` 내부뿐. 물리 step·시간표 불변(spec FR-012) |
| 5 | 공통 계약 한 곳 정의, 공유 계약 확정(V) | PASS | PASS | Pose 오차·Hamilton 곱 식을 한 곳에 둠(R3, [contracts/internal-equivalence.md](contracts/internal-equivalence.md)). 공유 계약 네 건은 확정 상태 |
| 6 | 실행 기록 항목 설계(VI) | PASS | PASS | 측정 기록 항목과 효율 비교 조건([contracts/perf-comparison.md](contracts/perf-comparison.md)), 기존 실행 기록 형식 불변 |
| 7 | 오류 구분·자원 정리·입력 불변성·반환 독립성(VII) | PASS | PASS | 오류 동등성·반환 배열 독립성·읽기 전용 시험(R5), lock·검사 전용 `MjData`·close/reset 계약 유지 |
| 8 | 보존할 계약, 동등성·회귀 시험, 사전 확정 성능 기준(VIII) | PASS | PASS | CON-005 목록(spec FR-014), 변경 전후 비교(R6), Benchmark·Windows 회귀(R9, R10), E11 관문(spec FR-022). E11 결과는 근거로만 쓰고 공식 코드에서 재측정 |

위반 없음. Complexity Tracking은 비워 둔다.

## Project Structure

### Documentation (this feature)

```text
specs/004-core-optimization/
├── plan.md
├── research.md            # R1–R11
├── data-model.md          # 내부 집계·비교 기록 엔티티
├── quickstart.md          # 시험·비교·측정 실행 절차
├── contracts/
│   ├── internal-equivalence.md   # 세 변경의 내부 계약과 공개 계약 연결
│   └── perf-comparison.md        # 조건, 측정 경계, 통계, 정규화, 기록 형식
├── checklists/
├── validation/            # 실행 C에서 작성: 시험·회귀·성능 판정 기록
└── tasks.md
```

### Source Code (repository root)

```text
core/motionlab_core/
├── collision.py           # E05: _check_locked, _pair_distance
├── transforms.py          # E06: _EYE3, _check_matrix, _check_rotation
│                          # E08-A: _hamilton, _pose_error_values, _pose_error_poses, quat_multiply·pose_error 내부 정리
└── replay.py              # E08-A: _physics_tick이 _pose_error_poses 사용

tests/
├── unit/
│   ├── test_rotation_validity.py      # 신규 (E06)
│   └── test_pose_error_paths.py       # 신규 (E08-A, spec FR-013)
├── integration/
│   ├── test_collision_result_selection.py  # 신규 (E05)
│   └── test_replay_physics.py         # 시험 1개 추가 (step별 공개·내부 일치)
└── perf/                  # 신규, pytest 수집 대상 아님(파일 이름에 test_ 없음)
    ├── README.md          # 사용법. quickstart.md를 가리킴
    ├── prepare.py         # base·후보 사본, 조건 YAML, 해시·환경 기록
    ├── worker.py          # Warm 워커
    ├── bench.py           # pilot·본·재확인 배치 실행(Warm/Cold, 교대 순서)
    ├── records.py         # 기능 결과 정규화
    ├── compare.py         # 변경 전후 기능·진단 비교, Benchmark 대조
    ├── summarize.py       # 분위수·bootstrap CI·관문 판정·요약
    ├── memory.py          # 대체된 메모리 배치(T035, trim 뒤 RSS)
    └── memdiag.py         # 메모리 진단(T036)과 메모리 관문 판정(T037, --judge)

baseline/core-optimization/<batch-id>/   # 커밋하는 측정 요약
baseline/core-optimization/pytest/<RunId>/  # pytest 세션 기록(--motionlab-record-dir)
runs/perf/<batch-id>/                    # 원시 측정 기록(Git 무시)
```

**Structure Decision**: 기존 저장소 구조(`docs/architecture.md §외부 의존성과 저장소 구조`)를 그대로 쓴다. 측정 도구는 시험 지원
구조인 `tests/` 아래 `perf/`에 두고, 기록은 `baseline/`(요약)과 `runs/`(원시)를 쓴다. 새 최상위 폴더는 만들지 않는다.

## Phase 0 결과

[research.md](research.md). 남은 NEEDS CLARIFICATION 없음. 주요 결정: R1 기준 `3dc47cc`와 개별 패치 적용, R3 공유 계산식,
R5 새 시험 위치, R6 변경 전후 비교와 메타데이터 구분, R7 E11 측정 절차 이식, R8 기록 위치, R9 Windows 추가 계측 없음.

## Phase 1 결과

- [data-model.md](data-model.md): 새 공개 엔티티 없음. 내부 집계 후보, 비교 기록, 측정 쌍·조건·판정.
- [contracts/internal-equivalence.md](contracts/internal-equivalence.md): 세 변경의 내부 계약과 지켜야 할 공개 계약.
- [contracts/perf-comparison.md](contracts/perf-comparison.md): 11조건, Warm/Cold 경계, 반복·순서, 통계·판정, 기능 결과
  정규화, 기록 형식.
- [quickstart.md](quickstart.md): 시험·비교·Benchmark·Windows·측정 실행 절차.

## 연계 문서 갱신 범위

- 공개 계약 문서(`specs/001-core-foundation/contracts/core-api.md`, `collision-policy.md`, `data-model.md`,
  `specs/002-benchmark-path-execution/contracts/*`, `specs/003-windows-integration/contracts/*`)는 의미가 바뀌지 않으므로 고치지
  않는다. 실행 C 마무리에서 각 문서와 코드가 여전히 일치하는지 확인만 한다.
- docflow 수정 안내(실행 C 완료 뒤 docflow Update): `docs/requirements.md §미결정`의 4단계 성능 수용 기준이 spec FR-022로
  확정됨, `docs/roadmap.md` 4단계 진행 상태, `experiment/` Git 미추적에 따른 E11 링크 처리.

## Complexity Tracking

없음.
