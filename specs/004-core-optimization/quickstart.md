# Quickstart: Core 최적화 검증 절차

구현(실행 C)이 끝난 뒤 기능을 끝까지 확인하는 실행 안내다. 내부 계약은
[contracts/internal-equivalence.md](contracts/internal-equivalence.md), 비교·측정 규칙은
[contracts/perf-comparison.md](contracts/perf-comparison.md)를 본다.

## 전제

- 1–3단계와 같은 환경. 새로 설치할 패키지는 없다. 시험 전에 Ubuntu·Windows 인터프리터 경로와 MuJoCo·NumPy·SciPy 버전을
  확인해 기록한다(Windows는 PowerShell에서 `&`로 호출, `AGENTS.md`).
- 저장소 루트에서 실행한다. 원본 Menagerie 자산이 있어야 한다.
- 측정과 다른 시험을 동시에 실행하지 않는다.

```bash
PY=/home/seolj/miniforge3/envs/motionlab/bin/python
```

## 1. 반영 전 확인 (spec FR-019)

```bash
git diff --stat fccf01c 3dc47cc -- core configs tests benchmark visualization
sha256sum experiment/core-optimization/e11-integration-validation/patches/e0{5,6}*.patch
git apply --check -p2 experiment/core-optimization/e11-integration-validation/patches/e05-results-only.patch
git apply --check -p2 experiment/core-optimization/e11-integration-validation/patches/e06-rotation-check.patch
```

기대: 첫 명령 출력 없음. 해시가 [research R1](research.md#r1-기준-소스와-반영-방식) 값과 같음. 두 `--check`가 오류 없이 끝남.

## 2. 세 변경의 새 시험 (US1–US3)

```bash
$PY -m pytest -rs tests/integration/test_collision_result_selection.py tests/unit/test_rotation_validity.py \
  tests/unit/test_pose_error_paths.py tests/integration/test_replay_physics.py
```

기대: 모두 통과. 공개·내부 Pose 오차 시험이 비트 단위 동일성을 확인한다(spec SC-002).

## 3. 전체 Ubuntu 시험 (spec SC-001)

```bash
$PY -m pytest -rs --motionlab-record-dir=baseline/core-optimization/pytest
```

기대: 실패 0. skip은 변경 전 실행과 같은 목록·사유(기존 환경 조건)만 허용(spec SC-001). 수집 수는 기존 수(E11 기준 1,359)에 새 시험 수를 더한 값이며 실제 수집 결과로 보고한다.

## 4. 변경 전후 기능 비교와 Benchmark 재검증 (spec SC-003, SC-004)

```bash
$PY tests/perf/prepare.py --batch func-<날짜> --base 3dc47cc --candidate HEAD   # 커밋 전 중간 확인은 --candidate WORKTREE
$PY tests/perf/compare.py --batch func-<날짜> --diagnostics --replays --benchmark
```

기대: 충돌·회전·Pose 오차 진단과 11조건 재생 기록의 정규화 결과 차이 0. Benchmark 36사례에서 기존 MATCH 손실 0, 신규 불일치 0,
기대 충돌 누락 0, 기존 불일치의 사유·분류 동일. 원본 파일 SHA-256 전후 동일.

## 5. 실제 Windows 회귀 (spec SC-005)

후보 커밋이 체크아웃된 상태에서 Core를 끄고 실행한다. 시험이 자기 Core를 WSL에서 시작하고 끝낸다.

```powershell
$repo = '\\wsl.localhost\Ubuntu-24.04\home\seolj\Workspace\projects\MotionLab'
& 'C:\Workspace\Environments\robot-control-playground-viewer\.venv\Scripts\python.exe' "$repo\tests\windows\run.py"
```

기대: 전체 통과. `win_execution.py`가 승인 경로 7개(정상 6, 기대 충돌 1)의 Viewer 실행과 headless 결과를 비교하고, 갱신
주기·명령 반영·TCP 표시·1배속 오차가 `configs/validation/tolerances.yaml`의 `windows` 기준 안이다. 결과는
`runs/windows/<RunId>/summary.csv`.

## 6. 성능 비교 (spec SC-006, SC-007)

```bash
$PY tests/perf/prepare.py --batch <batch-id> --base 3dc47cc --candidate HEAD
$PY tests/perf/bench.py --batch <batch-id> --stage pilot
$PY tests/perf/bench.py --batch <batch-id> --stage main --pairs 40
$PY tests/perf/summarize.py --batch <batch-id> --publish baseline/core-optimization/
```

독립 재확인은 새 `<batch-id>`로 `prepare.py`부터 다시 한다. 대상 재확인은 `--conditions <ID,...> --pairs 40`.

기대: 배치마다 `baseline/core-optimization/<batch-id>/summary.json`·`summary.md`·`commands.txt`가 생기고, 두 배치 모두
W-K-CYL·W-P-CYL p50 개선율 ≥10%, 11조건 p95 악화율 ≤5%, 11조건 CPU p50 증가율 ≤5%, 메모리 배치(`tests/perf/memory.py`)의 Warm 7조건에서 후보 `trim_rss(300) − trim_rss(50)` ≤ base + 5 MB와 후보 `trim_rss(300)` ≤ base × 1.05, 모든 쌍의 기능 결과 일치.
본 배치 한 번에 약 1시간 30분이 걸린다(E11 실측).

## 7. 공개 계약 무변경 확인 (spec SC-008)

```bash
git diff --stat 3dc47cc -- configs core/motionlab_core/contracts.py core/motionlab_core/errors.py core/motionlab_protocol visualization
```

기대: 출력 없음. `git diff 3dc47cc -- core/`의 변경 파일이 `collision.py`, `transforms.py`, `replay.py`뿐이다.

## 8. 기록 (spec SC-009)

`validation/`에 시험 수와 결과(성공·실패·미실행), 비교 결과, Benchmark·Windows 결과, 두 배치의 판정과 최종 판정
(`PASS`/`HOLD`/`FAIL`, [data-model §3.5](data-model.md#35-final-verdict)), 한계를 적는다.
