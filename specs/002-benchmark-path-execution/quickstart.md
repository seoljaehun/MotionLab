# Quickstart: Benchmark 및 경로 실행 검증 절차

이 문서는 구현이 끝난 뒤 기능을 끝까지 확인하는 실행 안내다. API는 [contracts/replay-api.md](contracts/replay-api.md), 경로 파일은
[contracts/path-format.md](contracts/path-format.md), 설정·기록은 [contracts/replay-config-and-records.md](contracts/replay-config-and-records.md),
Benchmark 파일은 [contracts/benchmark-trace.md](contracts/benchmark-trace.md)를 본다.

## 전제

- 1단계와 같은 환경(`specs/001-core-foundation/quickstart.md §전제`). 새로 설치할 패키지는 없다.
- 저장소 루트에서 실행한다. 원본 Menagerie 자산이 있어야 한다.
- Benchmark 원본 판독(§2)에만 `../robot-control-playground` 저장소가 필요하다. 없으면 §2는 건너뛰고, 원본 판독 시험은 사유와 함께 skip된다.
- `configs/validation/tolerances.yaml`의 `replay` 절이 승인 값으로 채워져 있어야 한다(research R13).

```bash
PY=/home/seolj/miniforge3/envs/motionlab/bin/python
```

## 1. 시험 전체 (spec SC-001)

```bash
$PY -m pytest -rs
```

기대: 1단계 시험과 이 기능 시험이 모두 통과한다. 원본 저장소가 없는 환경에서는 원본 판독 시험만 skip으로 보고된다.

## 2. Benchmark 변환과 재검증 (User Story 1)

```bash
mkdir -p runs
BENCH_OUT=$(mktemp -d "$PWD/runs/benchmark-quickstart.XXXXXX")
PYTHONPATH=core:benchmark $PY -m motionlab_benchmark.convert --source benchmark/e01_v6/source.yaml --output-dir "$BENCH_OUT"
PYTHONPATH=core:benchmark $PY -m motionlab_benchmark.revalidate --cases "$BENCH_OUT/cases.yaml" --output-dir runs
```

기대:

- `$BENCH_OUT/cases.yaml`에 36개 사례(DEV 20, 기능 16), `$BENCH_OUT/scenes/`에 변환 장면이 있다.
- `revalidation.csv` 36행 모두 `comparison`이 있고, `MATCH`가 아닌 행은 `reason_code`가 있다(spec SC-002).
- `revalidation-report.md`에 원본 파일 SHA-256 전후 비교가 "변화 없음"으로 적힌다(spec SC-003).
- 다시 실행해도 `cases.yaml`, `scenes/`, `revalidation.csv`의 내용(RunId 열 제외)이 같다.

## 3. 기구학적 재생 (User Story 2)

```bash
PYTHONPATH=core $PY -m motionlab_core.replay_run --config configs/replay/kinematic-example.yaml
```

기대: 종료 코드 0. 기록 폴더의 `summary.csv`에 `verdict`, `sample_count`가 있고 `sim_time_end_s`가 시작 시각과 같다. `samples.csv`에 표본별 관절 상태·TCP·판정이 있다.
기대 충돌을 확인하려면 `configs/replay/`에 기구학 설정 사본을 만들고
`path: ../../benchmark/e01_v6/paths/edge-hit-obs-simple-direct.yaml`로 지정한다. 같은 설정에
`timetable: {rule: constant_joint_speed, max_joint_speed_rad_s: 0.5, min_segment_s: 0.1}`을 추가한다.
수치는 [허용차 설정](../../configs/validation/tolerances.yaml)의 `replay` 절을 따른다.
실행이 완료되면 종료 코드 0, `verdict = INVALID`이고 `first_invalid_*`가 채워진다.

## 4. 물리 기반 실행 (User Story 3)

```bash
PYTHONPATH=core $PY -m motionlab_core.replay_run --config configs/replay/physics-example.yaml
```

기대: 종료 코드 0. `summary.csv`에 `acceptance`, `final_error_max_rad`, `forbidden_contact_count`, `wall_time_s`, `sim_time_end_s`가 있고,
`timeseries.csv`에 참조·실제 관절 상태와 추종 오차가 있다. 기본 예제의 `acceptance`는 `NOT_EVALUATED`다.
승인된 정상 재생 경로의 `PASS`는 §5에서 확인한다(spec SC-006).

## 5. 두 모드 비교와 정상 재생 범위 (spec SC-004)

통합 시험은 승인된 정상 재생 경로(`benchmark/e01_v6/paths/` 중 `purpose: normal`이고 `approval`이 있는 것)마다
같은 입력과 시간표로 두 모드를 실행한다. 장애물 배치가 서로 다른 장면 3개 이상을 다루고, 경로마다 기구학 `VALID`와 물리 `PASS`를 확인한다.

```bash
$PY -m pytest tests/integration/test_replay_benchmark_paths.py
```

## 6. 기준선 기록

```bash
$PY -m pytest --motionlab-record-dir=baseline/benchmark-path-execution
```

기대: `baseline/benchmark-path-execution/<RunId>/summary.csv`에 실행 시간·CPU·메모리와 시험 통과 수가 있다. 합격 기준은 없다.
