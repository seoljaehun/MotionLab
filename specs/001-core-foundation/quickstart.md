# Quickstart: Core 기반 및 검증 검증 절차

이 문서는 구현이 끝난 뒤 기능을 끝까지 확인하는 실행 안내다. API는 [contracts/core-api.md](contracts/core-api.md),
판정 규칙은 [contracts/collision-policy.md](contracts/collision-policy.md), 기록 형식은
[contracts/run-config-and-records.md](contracts/run-config-and-records.md)를 본다.

## 전제

- Ubuntu(WSL2)에서 motionlab conda 환경: `/home/seolj/miniforge3/envs/motionlab/bin/python`
  (`docs/requirements.md CON-001`, 패키지는 [research.md](research.md) §확인한 환경). 새로 설치할 패키지는 없다.
- 저장소 루트에서 실행한다. 원본 자산 `third_party/menagerie/universal_robots_ur5e/`가 있어야 한다.
- GUI와 Benchmark 자산은 쓰지 않는다.

```bash
PY=/home/seolj/miniforge3/envs/motionlab/bin/python
```

## 1. 시험 전체 (spec SC-001)

```bash
$PY -m pytest
```

기대: 모든 시험 통과. 범주별로 나눠 실행하려면 `tests/unit`, `tests/integration`, `tests/reference`를 지정한다.

## 2. 성능 기준선 기록 (spec SC-011)

```bash
$PY -m pytest --motionlab-record-dir=baseline/core-foundation
```

`=`로 붙여 쓴다. 띄어 쓰면 폴더가 이미 있을 때 pytest가 그 폴더를 시험 경로로 보고 `tests/conftest.py`를 읽기 전에
옵션을 해석해 `unrecognized arguments`로 끝난다.

기대: `baseline/core-foundation/<RunId>/summary.csv`에 실행 시간·CPU·메모리와 시험 통과 수가 있다. 합격 기준은 없다.

## 3. headless 실행과 기록 (User Story 1, 6)

```bash
PYTHONPATH=core $PY -m motionlab_core.run --config configs/runs/example.yaml
```

기대: 종료 코드 0, `output_dir/<RunId>/`에 `run.log`·`config.yaml`·`summary.csv`가 있다. `timeseries: true`로 바꾸면
`timeseries.csv`가 추가된다. 같은 설정으로 두 번 실행하면 `final_q1`…`final_q6`와 `sim_time_end_s`가 같다.

## 4. 오류 처리 확인 (spec SC-008)

```bash
PYTHONPATH=core $PY -m motionlab_core.run --config tests/fixtures/runs/invalid_unknown_key.yaml; echo "exit=$?"
```

기대: `exit=2`, 기록 폴더를 만들지 않고 설정 오류 메시지를 출력한다.

## 5. 대화형 확인 (선택)

```bash
PYTHONPATH=core $PY -c "
from motionlab_core import Simulation, load_scene
with Simulation(load_scene('configs/scenes/default.yaml')) as sim:
    print(sim.scene.scene_id, sim.time())
    print(sim.kinematics.tcp_pose())
    print(sim.collision.check_state(sim.joint_state().positions).verdict)
"
```

기대: 장면 ID, 시간 `0.0`, Home의 TCP Pose, `VALID`(Home에서 최소 거리는 바닥–shoulder_link 약 3.0 mm, margin 2 mm).

## 6. 원본 자산 보존 (spec SC-010)

시험 `tests/integration/test_asset_integrity.py`가 원본 27개 파일의 sha256 manifest를 시험 전후로 비교한다. 1번 시험에 포함된다.
