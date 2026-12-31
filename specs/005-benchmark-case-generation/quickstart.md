# Quickstart: Benchmark 제작 및 실행 통합 검증

이 기능이 끝까지 동작함을 확인하는 실행 안내다. 형식과 규칙은 [data-model.md](data-model.md)와 [contracts/](contracts/)를 따른다.
Ubuntu 명령은 WSL 셸에서, Windows 명령은 Windows PowerShell에서 `&`로 실행한다(`AGENTS.md`).

```bash
cd /home/seolj/Workspace/projects/MotionLab
PY=/home/seolj/miniforge3/envs/motionlab/bin/python
```

## 0. 환경 확인 (spec FR-012)

```bash
PYTHONPATH=core:benchmark $PY -m motionlab_casegen env-check
```

기대: OMPL 2.0.2 import, RRT-Connect·PRM 정확해, 콜백·seed 확인 `OK`. 실패하면 원인과 사용자가 설치할 항목이 출력된다.

## 1. 착수 기준선 (spec SC-007)

```bash
$PY -m pytest -rs --motionlab-record-dir=baseline/benchmark-case-generation/pytest
```

기대: 통과 수·skip 목록이 기록된다. 최종 회귀(§6)는 이 skip 목록과 대조한다.

## 2. 도구와 카탈로그 headless 시험 (spec US1, FR-011, FR-021–FR-024)

```bash
$PY -m pytest -rs tests/unit/test_casegen_*.py tests/integration/test_casegen_*.py \
  tests/unit/test_benchmark_catalog.py tests/integration/test_service_benchmark.py tests/unit/test_dependency_direction.py \
  tests/integration/test_runtime_without_ompl.py
```

기대: 해석 기준 장면에서 직접 연결·조밀 검증·탐색 분류·정확해 거부가 기대와 같고, 카탈로그 오류 사례가 모두 거부되며, Core·통신·
Viewer가 `ompl`·`motionlab_casegen`을 import하지 않고 `ompl` 없이 서비스가 공식 사례를 로드한다.

## 3. 한 사례 제작 (spec US1)

제작 중인 후보에 쓰는 절차다. 예시의 `short-move`는 이미 승인됐으므로 그대로 실행하면 `validate`가 덮어쓰기를 거부한다. 새 후보의
파일로 바꿔 실행한다.

```bash
C=experiment/benchmark-generation/open-space/short-move/candidate.yaml
PYTHONPATH=core:benchmark $PY -m motionlab_casegen direct $C
PYTHONPATH=core:benchmark $PY -m motionlab_casegen plan $C          # 직접 연결이 의도한 BLOCKED일 때만
PYTHONPATH=core:benchmark $PY -m motionlab_casegen validate $C
PYTHONPATH=core:benchmark $PY -m motionlab_casegen promote-review benchmark/cases/open-space/short-move
PYTHONPATH=core:benchmark $PY -m motionlab_casegen type-report open-space
```

기대: `validation.yaml`의 `auto_result: PASS`, 물리 `PASS` 또는 `FAIL` 확정, 검토 목록 등록, 유형 검토 보고 작성.

## 4. Windows 실화면 검토 (spec US2, US3)

검토 목록을 보이는 서비스 설정(`benchmark.show_review: true`)으로 Core를 시작한다.

```bash
PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/review.yaml
```

```powershell
& 'C:\Workspace\Environments\robot-control-playground-viewer\.venv\Scripts\python.exe' '\\wsl.localhost\Ubuntu-24.04\home\seolj\Workspace\projects\MotionLab\visualization\run_viewer.py'
```

기대: [유형]에서 유형을 고르면 사례 목록에 "승인 대기" 후보가 보이고, [적용] → 장면·시작 자세·목표 마커 표시, `reference`·`direct`
경로를 두 모드로 실행할 수 있다. 검토 목록이 비어 있으면(현재 상태) 공식 사례만 보인다. 사용자 결정은 다음으로 기록한다.

```bash
PYTHONPATH=core:benchmark $PY -m motionlab_casegen record-approval benchmark/cases/open-space/short-move \
  --decision approved --quote "<사용자 결정 원문>" --decided-on <YYYY-MM-DDTHH:MM>
```

## 5. 공식 카탈로그 재검증과 E01 참조 검사 (spec US4, US5, FR-037, FR-039)

```bash
PYTHONPATH=core:benchmark $PY -m motionlab_casegen revalidate-catalog benchmark/catalog.yaml
$PY -m pytest -rs tests/integration/test_benchmark_official.py
git grep -nP 'E01|e01_v6|motionlab_benchmark|\b(DEV|EDGE|NEAR|INVALID)-[A-Za-z0-9]|\b(dev|edge-hit)-(free|obs)' -- benchmark configs core visualization tests
```

기대: 10개 유형 × 2~3개 승인 사례, 저장된 검증 기록과 일치. `git grep`은 E01 제거(tasks Phase 10) 뒤 출력이 없어야 한다.

## 6. 전체 회귀 (spec SC-007, SC-008)

```bash
$PY -m pytest -rs --motionlab-record-dir=baseline/benchmark-case-generation/pytest-final
```

```powershell
$repo = '\\wsl.localhost\Ubuntu-24.04\home\seolj\Workspace\projects\MotionLab'
& 'C:\Workspace\Environments\robot-control-playground-viewer\.venv\Scripts\python.exe' "$repo\tests\windows\run.py"
```

기대: Ubuntu 실패 0, skip 목록이 §1과 같음. E01 제거로 줄어든 시험은 `validation/e01-inventory.md`의 목록으로 설명된다. Windows 전체 통과, 공식 사례 선택·로드·실행·전환·오류 확인 통과. 최종 사용자 확인을
`specs/005-benchmark-case-generation/validation/windows-checklist.md`에 기록한다.
