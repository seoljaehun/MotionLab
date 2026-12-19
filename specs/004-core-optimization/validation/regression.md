# Core 최적화 통합 회귀 검증

- 확인일: 2026-12-18 (KST).
- 기준: `3dc47cc7176bed7199d2fe15bbf565b30f7e3571`.
- 승인 후보: `dacc22eeb5989906ae62769765935280f72ba46c` (E05+E06+E08-A).

## T020 — Ubuntu 전체 시험

```bash
PY=/home/seolj/miniforge3/envs/motionlab/bin/python
$PY -m pytest -rs --motionlab-record-dir=baseline/core-optimization/pytest
```

| 항목 | 변경 전(T003) | 후보 |
| --- | ---: | ---: |
| 수집 | 1,359 | 1,435 |
| 통과 | 1,358 | 1,435 |
| 실패 | 1 (개별 재확인 통과) | 0 |
| 오류 | 0 | 0 |
| skip | 0 | 0 |

승인된 로컬 TCP 소켓 사용 환경에서 전체 시험 단일 세션 종료 코드 0, pytest 경과 241.01초.
기존 간헐적 실패 시험 `test_silent_connection_gives_way_to_another_app`도 통과했다.
신규 시험은 충돌 14개, 회전 24개, Pose 오차 및 물리 실행 38개로 총 76개이며 1,359 + 76 = 1,435로 수집 수가 일치한다.

세션 기록은 `baseline/core-optimization/pytest/20261218T090620Z-58f91f/summary.csv`에 있다.
Python 3.14.8, MuJoCo 3.17.0, NumPy 2.4.6, SciPy 1.18.1, Menagerie `8161bba264d7fa7c99ca301e91e7fb44737676ad`.
기록상 경과 241.126초, CPU user 128.06초 및 system 25.20초, peak RSS 816.258 MiB.

`git diff --stat 3dc47cc -- tests/`는 9개 파일(Phase 2 비교 도구 및 README 5개, 신규 pytest 파일 3개, `test_replay_physics.py` 38줄 추가)을 보여 준다.
T020의 diff 조건은 Phase 2 도구도 포함하는 실제 기준 커밋 차이를 고려하여 pytest 파일을 확인했다.
`git diff --name-status 160344434 -- tests/`의 결과는 신규 시험 세 파일과 기존 물리 재생 시험 파일 하나뿐이다.
기존 시험의 입력·임계값 수정과 삭제는 없으며 추가된 시험 함수 한 개만 확인했다.
SC-001 및 T020 통과.

## T021 — 승인 커밋 기반 기능·Benchmark 비교

```bash
$PY tests/perf/prepare.py --batch phase6-regression-20261218 --base 3dc47cc --candidate dacc22eeb
$PY tests/perf/compare.py --batch phase6-regression-20261218 --diagnostics --replays --benchmark
```

양쪽은 동일 Ubuntu Python 환경의 독립 소스 사본이다. 준비 및 비교 명령 종료 코드 0.
원시 기록과 `sources.json`, `env-before.json`, `compare-*.json`은 `runs/perf/phase6-regression-20261218/`에 있다.

| 비교 | 결과 | 차이 |
| --- | --- | ---: |
| 충돌 | 기본·Box·Multi 장면의 판정·거리·위반 목록·최근접점·구간·오류 | 0 |
| 회전 | 유효성·변환·FK 진단 | 0 |
| Pose 오차 | 219쌍 비트 비교 및 오류 | 0 |
| 재생 | 기구학 6조건, 물리 5조건(양쪽 총 22회) | 0 |
| Benchmark | 양쪽 각각 36사례, MATCH 28 / MISMATCH 8 | 0 |

재생 조건별 결과 digest가 양쪽 모두 일치했다. 기구학 Free 172표본·Box 331·Cylinder 593·Edge 315(기대 충돌 INVALID), 물리 Free 1,855 step·Box 2,647·Cylinder 3,957(모두 PASS)이다.
Benchmark 사례별 정규화 비교 차이 0, 기존 MATCH 손실 0, 신규 불일치 0, 기대 충돌 누락 0, 기존 불일치 분류·사유 동일.
SC-003·SC-004 및 T021 통과.

`sources.json`의 Core·설정·Menagerie 해시 69개 중 변경은 `collision.py`, `replay.py`, `transforms.py`뿐이다.
Benchmark 원본 파일 25개의 SHA-256 전후 동일을 확인했다.
Benchmark 보호 사본의 SHA-256 역시 원본과 동일했다.

## T022 — 실제 Windows 전체 회귀

Windows PowerShell에서 다음 명령을 실행했다. Windows Python 3.14.8, MuJoCo 3.17.0, NumPy 2.4.6, PySide6 6.12.0.

```powershell
$repo = '\\wsl.localhost\Ubuntu-24.04\home\seolj\Workspace\projects\MotionLab'
& 'C:\Workspace\Environments\robot-control-playground-viewer\.venv\Scripts\python.exe' "$repo\tests\windows\run.py"
```

23개 전체 통과, 실패·오류·skip 0, 408.848초, 종료 코드 0. 승인 경로 7개(정상 6개, 기대 충돌 1개)의 기구학·물리 14실행에서 Viewer 판정·종료 사유·기록이 headless와 일치했다. 1배속 시간 오차도 5% 이하임을 기존 시험 단언으로 확인했다.

| 정량 지표 | 실측 | 승인 기준 (`configs/validation/tolerances.yaml` §windows) |
| --- | ---: | ---: |
| 승인 경로 표시 최소 갱신률 | 27.533 Hz | ≥20 Hz |
| 명령 반영 최대 시간 | 0.281 s | ≤0.5 s |
| 연결 단절 표시 최대 시간 | 2.090 s | ≤2.5 s |
| TCP 표시 위치 최대 오차 | 1.6883e-16 m | ≤1e-6 m |
| TCP 표시 회전 최대 오차 | 7.2114e-16 rad | ≤1e-6 rad |
| 1배속 시간 비율 오차 | 시험 단언 통과 | ≤0.05 |

갱신률을 의도적으로 낮추거나 최소화한 시험에서도 재생 표본 172개 및 물리 1,855 step이 동일했다.
결과 폴더 `runs/windows/20261218T091223.885119Z/`, 정량 기록 `summary.csv`, 전체 실행 로그 `execution.log`.
SC-005 및 T022 통과.

## T023 — 공개 계약 확인

- `git diff --stat 3dc47cc -- configs core/motionlab_core/contracts.py core/motionlab_core/errors.py core/motionlab_protocol visualization`: 출력 없음.
- `git diff --name-only 3dc47cc -- core`: `collision.py`, `replay.py`, `transforms.py` 세 파일만 출력.
- T021의 독립 사본을 각각의 Python 프로세스에서 import해 `motionlab_core` 공개 이름 90개, `motionlab_core.__all__`, `transforms.__all__` 17개를 대조했다. 모두 동일하다.
- 세 파일의 diff는 E05·E06·E08-A의 승인된 내부 변경과 일치하며 공개 함수 시그니처·설정·자료형·오류 정의·통신·기록 계약 변경은 확인되지 않았다.
- SC-008 및 T023 통과.

Phase 6 정확성·회귀 관문 통과. 공식 성능 판정은 Phase 7에서 수행한다.
