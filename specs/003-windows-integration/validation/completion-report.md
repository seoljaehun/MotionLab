# 프로젝트 완료 검증 (T059)

`docs/project-overview.md §프로젝트 성공 기준`의 기준마다 증거를 연결하고 충족 여부를 적는다(spec FR-033, SC-013). 증거가 없거나 미실행이면 미충족이다.

- 판정일: 2026-12-15. 판정 대상 코드: `d37f63d`(Core·앱 코드는 `7c227f4`와 같음)
- **결과: 5개 기준 모두 충족**

## 이번 판정에 쓴 실행

| 구분 | 결과 | 근거 |
| --- | --- | --- |
| Ubuntu 자동 시험 전체 | 1353개 통과, 실패·skip 0개 | 2026-12-15 `python -m pytest -q -rs`, [작업 기록](../progress.md) |
| 실제 Windows 자동 시험 | 21개 통과, 종료 코드 0 | 2026-12-15 [측정값](windows-summary.csv), [작업 기록](../progress.md) |
| 사용자 확인 | 11개 항목 모두 성공, 미실행 0개 | [Windows 사용자 확인](windows-checklist.md) |

## 기준별 증거

### 1. Ubuntu Core와 headless 시험, 수치 검증 — 충족

- 1단계: 689개 통과. [기준선](../../../baseline/core-foundation/20261214T082637Z-380fbb/summary.csv), [수렴 기록](../../001-core-foundation/progress.md)
- 독립 기준값: [기구학](../../../tests/reference/ref_kinematics.py), [형상 거리](../../../tests/reference/ref_geometry.py)를 [기구학 시험](../../../tests/integration/test_kinematics.py), [충돌·거리 시험](../../../tests/integration/test_collision_state.py)에서 쓴다.
- 동역학·구동·외력: [동역학 시험](../../../tests/integration/test_dynamics.py), [구동·외력 시험](../../../tests/integration/test_actuation_forces.py)
- 정상·경계·오류 사례: [구간 검사 시험](../../../tests/integration/test_collision_interval.py), [오류 구분 시험](../../../tests/integration/test_error_coverage.py)
- GUI 비의존: [의존 방향 시험](../../../tests/unit/test_dependency_direction.py)

### 2. Benchmark 출처·버전·변환 근거와 재검증 추적 — 충족

- 출처와 버전: [source.yaml](../../../benchmark/e01_v6/source.yaml)(`E1-fixture-v6.0`, manifest SHA-256)
- 사례별 변환 근거와 결과: [revalidation.csv](../../../benchmark/e01_v6/revalidation.csv) 36개, [재검증 보고](../../../benchmark/e01_v6/revalidation-report.md). `MATCH` 28개, `MISMATCH` 8개이며 불일치도 사례별로 기록돼 있다. 이 기준은 추적 가능성을 요구하고 전부 일치할 것을 요구하지는 않는다.
- 기록의 완전성과 원본 보존: [산출물 시험](../../../tests/integration/test_benchmark_artifacts.py), [원본 판독 시험](../../../tests/integration/test_benchmark_source_real.py)

### 3. 두 실행 모드를 각각 검증 — 충족

- 2단계: 정상 경로 6개가 기구학적 재생 `VALID`, 물리 기반 실행 `PASS`. [두 모드 통합 시험](../../002-benchmark-path-execution/phase-8-revalidation.md#t047-두-모드-통합-시험)
- 기구학적 재생의 적용 상태와 판정: [기구학 시험](../../../tests/integration/test_replay_kinematic.py), [기대 충돌 시험](../../../tests/integration/test_replay_benchmark_collision.py)
- 물리 기반 실행의 실제 움직임·추종 오차·접촉: [물리 시험](../../../tests/integration/test_replay_physics.py), [정상 경로 시험](../../../tests/integration/test_replay_benchmark_paths.py)
- 화면에서 시작한 실행: [실행 시험](../../../tests/windows/win_execution.py)이 정상 6개와 기대 충돌 1개를 두 모드로 실행해 GUI 없는 실행과 같은 판정·기록을 확인했다. 사용자 확인 5·6번도 두 모드로 성공했다.

### 4. Ubuntu–Windows 일치와 실제 화면 확인 — 충족

| 확인할 것 | 자동 시험 | 사용자 확인 |
| --- | --- | --- |
| 명령과 상태의 일치 | [표시](../../../tests/windows/win_display.py), [편집](../../../tests/windows/win_editing.py), [실행](../../../tests/windows/win_execution.py) | 3–5번 |
| 장면 표시 | [표시](../../../tests/windows/win_display.py) | 1, 7, 11번 |
| 카메라 | [표시](../../../tests/windows/win_display.py) | 2번 |
| 관절 조작 | [편집](../../../tests/windows/win_editing.py) | 3번 |
| 두 실행 모드 | [실행](../../../tests/windows/win_execution.py) | 5, 6번 |
| 오류 처리와 재연결 | [연결](../../../tests/windows/win_connection.py), [Core 쪽 단절](../../../tests/integration/test_service_disconnect.py) | 3, 8–10번 |
| 화면 갱신과 물리 계산의 독립 | [갱신](../../../tests/windows/win_refresh.py) | 해당 없음 |

### 5. 환경·설정·모델·데이터·결과와 시간·CPU·메모리 기록 — 충족

- 기록 항목의 시험: [실행 기록](../../../tests/integration/test_recording.py), [경로 실행 기록](../../../tests/integration/test_replay_records.py), [화면에서 시작한 실행의 기록](../../../tests/integration/test_service_runs.py)
- 시험 전체의 시간·CPU·메모리: [1단계 기준선](../../../baseline/core-foundation/20261214T082637Z-380fbb/summary.csv), [2단계 기준선](../../../baseline/benchmark-path-execution/20261215T062815Z-75a464/summary.csv)
- Windows 환경과 측정값: [환경](windows-environment.md), [측정값](windows-summary.csv)

## 남은 일과 한계

- 판정 뒤 Phase 8에서 `d370bb5`로 Ubuntu 전체 시험(1353개)과 실제 Windows 시험(21개)을 다시 통과했고 [3단계 성능 기준선](../../../baseline/windows-integration/20261215T133046Z-3a463f/summary.csv)을 남겼다. 위 판정은 이 결과를 쓰지 않았고 바뀌지 않는다.
- converge에서 찾은 4건(T064–T067)을 판정 뒤에 고쳤다. 고친 코드로 Ubuntu 전체 시험(1357개)과 실제 Windows 시험(22개)을 통과했다. 화면 식별 영역에 "실행" 줄이 늘었으며, 이 변경은 사용자 확인 11개 항목을 수행한 뒤에 생겼다.
- T068(읽지 못한 경로의 이유를 화면에 표시) 뒤 Ubuntu 전체 시험 1358개를 통과했다. 실제 Windows 전체 시험은 23개 중 1개가 실패했다. `dev-free-short-complex-direct` 물리 기반 실행 한 번의 실시간 비율이 0.925로 허용(±5%)을 벗어났고, 판정과 기록은 GUI 없는 실행과 같았다. 이어서 실행 시험 파일을 3번 반복해 모두 통과했으며(오차 최대 0.083%), 원인은 확인하지 못했다.
- T069(연결이 끊기면 "실행" 줄에 "현재 상태 아님"을 표시) 뒤 Ubuntu 전체 시험 1359개와 실제 Windows 전체 시험 23개를 모두 통과했다. 위의 실시간 비율 실패는 다시 나오지 않았다(오차 최대 0.11%).
- Windows 쪽에서는 화면 갱신 속도와 반영 시간을 쟀다. 앱 프로세스의 CPU·메모리 사용량은 재지 않았다.
- 실행별 원본 기록은 `runs/`에 있으며 git에 포함되지 않는다.

## DocFlow 반영

2026-12-16에 3단계 완료와 Windows 실환경 검증 근거, 통신·모델 로딩·렌더링 방식, 승인된 정량 수용 기준을 반영했다. [로드맵](../../../docs/roadmap.md#단계), [아키텍처](../../../docs/architecture.md#위험과-미결정), [공통 요구사항](../../../docs/requirements.md#품질-요구사항).
