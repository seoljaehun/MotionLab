# Benchmark 제작 착수 전 확인

## T001 — 기준 소스·환경·설정

- 확인일: 2026-12-21 (KST).
- 브랜치: `005-benchmark-case-generation`. HEAD: `a929465a3d660fbe6593c8657d2da27cd120f0aa`.
- `git status --short`: 출력 없음(작업 트리 Clean).
- research R1의 착수 기준 `8ea57c94d`는 HEAD의 조상이다. `git diff --name-only 8ea57c94d HEAD`의 변경은 이 기능 문서
  (`specs/005-benchmark-case-generation/`)와 착수 문서(`kickoff/benchmark-case-generation.md`)뿐이며 코드·설정·시험·자산 변경은 없다.
- 체크리스트: `checklists/requirements.md` 16/16, `checklists/benchmark-case-generation.md` 36/36.

### 실행 환경

| 항목 | Ubuntu (`/home/seolj/miniforge3/envs/motionlab/bin/python`) | Windows (`C:\Workspace\Environments\robot-control-playground-viewer\.venv\Scripts\python.exe`) |
| --- | --- | --- |
| Python | 3.14.8 (conda-forge) | 3.14.8 |
| MuJoCo | 3.17.0 | 3.17.0 |
| NumPy | 2.4.6 | 2.4.6 |
| PyYAML | 6.0.3 | 미확인(Viewer 환경 요구 아님) |
| OMPL | 2.0.2 (`conda-meta/ompl-2.0.2-np2py314h4dea8b9_2.json`; 모듈에 `__version__` 없음, import 성공) | 해당 없음(오프라인 제작 도구는 Ubuntu 전용, R2) |
| PySide6 | 해당 없음 | 6.12.0 |

Ubuntu는 venv Python으로 직접 import했다. Windows는 Windows PowerShell에서 venv `python.exe`를 `&`로 호출해 import했다(`AGENTS.md`).
패키지 변경 없음.

### 공식 설정 파일 SHA-256

| 파일 | SHA-256 |
| --- | --- |
| `configs/collision/default.yaml` | `7815bf1d8afa9dd40415fdf632d6ff0799db64316a44bbcc57b2d3542c4b2bbb` |
| `configs/validation/tolerances.yaml` | `dcb359057734b5b36e08c6e9a80405bd84ed2774689bff950886ffbbc4e8edb9` |
| `configs/service/default.yaml` | `fbd43041d61f40e452516e31e901fda027e09fbb2b71e88e1ff0bcc60a5991dd` |

`configs/collision/default.yaml`·`configs/validation/tolerances.yaml`은 이 기능에서 바꾸지 않는다(spec FR-004). 이후 해시가 다르면
멈추고 영향 분석을 한다. `configs/service/default.yaml`은 E01 교체(Phase 6)에서 바뀌는 대상이다.

### 보존 대상 SHA-256 (T060 보충, 2026-12-31)

착수 때 보존 대상의 해시를 적지 않아 T060에서 보충했다. 착수 커밋 `a929465a3`의 `benchmark/e01_v6/`·`benchmark/motionlab_benchmark/`
파일 59개를 Git에서 읽어 만든 목록이 `e01-preserved.sha256`이고, 당시 파일과 모두 같았다. E01 자산을
제거한 뒤 이 목록도 삭제했다([e01-inventory.md](e01-inventory.md) §8).

## T002 — 착수 기준선 Ubuntu 전체 시험

- 명령: `/home/seolj/miniforge3/envs/motionlab/bin/python -m pytest -rs --motionlab-record-dir=baseline/benchmark-case-generation/pytest`
  (저장소 루트, WSL 셸, 샌드박스 밖 실행).
- 결과: 수집 1,461개, 통과 1,461개, 실패 0, 오류 0, skip 0. 230.01 s. 종료 코드 0. skip 목록 없음.
- 자원 기록: `baseline/benchmark-case-generation/pytest/20261221T125322Z-d06cee/summary.csv`
  (pytest 9.0.2, SciPy 1.18.1, psutil 7.2.2, Menagerie `8161bba264d7fa7c99ca301e91e7fb44737676ad`, RSS 최대 788.8 MiB).
- 기록의 `git_dirty=true`는 실행 중 이 기능의 새 문서(`validation/preflight.md`, `validation/e01-inventory.md`)가 미추적
  상태였기 때문이다. 코드·설정·시험·자산은 HEAD `a929465a3`와 같다.
- 수집 수 1,461개는 4단계 완료 보고의 통과 수(research R1)와 같다. 이 결과를 spec SC-007의 "변경 전 실행" 기준으로 쓴다.

## T004 — 사용자가 정한 수용 기준 (research R14)

실행 B 중 2026-12-21 사용자 결정(`progress.md` 2026-12-21 21:38 항목). 시험 전에 확정한 기준이다(헌법 III).

1. **최소 여유 거리** — 공식 참조 경로의 최종 최소 거리(기존 고정 쌍 2개 제외)가 0.02 m
   (`configs/validation/tolerances.yaml` `replay.min_clearance_m`) 이상이어야 한다. 예외 없음. 좁은 공간 유형은 후보 설계 때 양옆
   여유를 0.02 m보다 크게 잡는다. 사용자 원문:

   > 최소 여우 거리는 0.02m로 하고 narrow 같은 경우는 애초에 유형 및 case를 만들 때 양옆 여유를 0.02m 보다 크게 설계해서 경로우회를
   > 할 때 여유거리가 0.02m보다 작아지지 않게 해줘. 예외는 없어.

2. **유형별 대표 회피 사례 범위** — 직접 연결이 의도한 위반으로 `BLOCKED`인 대표 사례를 `single-obstacle`, `barrier`,
   `cluttered-space`, `shelf`, `narrow-passage`, `container`, `self-collision`, `ground`에서 각 1개 이상 둔다. `open-space`는 모든 사례가
   직접 연결 `VALID`, `tabletop`은 사례별 의도를 따른다. 사용자 원문:

   > 너가 추천한대로 진행해줘.

## T030 — 제작 환경 확인 (`env-check`, spec FR-012, research R2)

2026-12-21 14:18 UTC(2026-12-21 23:18 KST), HEAD `1a9f3c9f5`(Phase 3 구현 미커밋 상태), Ubuntu `motionlab` conda 환경.

```bash
PYTHONPATH=core:benchmark /home/seolj/miniforge3/envs/motionlab/bin/python -m motionlab_casegen env-check
```

결과 `env_check: OK`, 종료 코드 0. 기록은 `experiment/benchmark-generation/env-check.yaml`(Git 미추적).

| 항목 | 결과 |
| --- | --- |
| 버전 | Python 3.14.8, MuJoCo 3.17.0, NumPy 2.4.6, OMPL 2.0.2(`conda-meta`에서 읽음. `ompl` 모듈은 버전을 노출하지 않음) |
| import | `from ompl import base, geometric, util` 성공(시도 하위 프로세스 안) |
| 2차원 막힌 상자, RRT-Connect seed 101 | `Exact solution`, 끝점 일치, 콜백 상태 71회·motion 110회, 종료 코드 0 |
| 같은 문제, 다른 프로세스에서 seed 101 다시 | 같은 경로(waypoint 18개 모두 같음) — seed 재현 확인 |
| 2차원 막힌 상자, PRM seed 404 | `Exact solution`, 끝점 일치, 콜백 상태 26회·motion 165회, 종료 코드 0 |
| 6차원 Core 콜백 탐색(빈 장면, Home → pan +0.5, RRT-Connect seed 101, 10 s) | `EXACT` 채택, 1.07 s, 종료 코드 0 |
| 자원 수명 | 모든 시도 프로세스 종료 코드 0. 이번 실행의 stderr에는 nanobind leak 경고가 없었다(경고가 나와도 기록만 하고 판정에 쓰지 않음, R2) |

사용자 설치 필요 항목: 없음.
