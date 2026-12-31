# MotionLab Benchmark

## 공식 Benchmark

[`catalog.yaml`](catalog.yaml)이 공식 사례의 단일 목록이다. 10개 유형에 사용자가 실화면으로 승인한 사례가 2~3개씩 있다.

| 위치 | 내용 |
| --- | --- |
| `catalog.yaml` | 승인된 공식 사례 |
| `review.yaml` | 사용자 결정을 기다리는 후보. 서비스 설정의 `show_review`가 `true`일 때만 앱에 보인다 |
| `types.yaml` | 유형 순서·의도와 장애물 색 |
| `scenes/`, `cases/<유형>/<사례>/` | 장면, 직접 경로, 참조 경로, 검증 기록, 승인 기록. 카탈로그에 없는 사례는 교체된 후보의 기록이다 |
| `validation/` | 유형별 검토 보고 |
| `motionlab_casegen/` | 오프라인 사례 제작·검증 도구 |

## 사용

저장소 루트에서 실행한다. `PY`는 Ubuntu `motionlab` 환경의 Python이다.

```bash
PY=/home/seolj/miniforge3/envs/motionlab/bin/python
```

**사례 목록과 공통 입력 읽기** — `PYTHONPATH=core $PY`로 실행한다. OMPL과 제작 도구는 필요 없다.

```python
from motionlab_core.benchmark_catalog import load_benchmark_catalog

catalog = load_benchmark_catalog()  # benchmark/catalog.yaml
for case in catalog.entries:
    print(case.key, case.display_name, case.approval_status, case.error or "정상")

case_input = catalog.case_input("single-obstacle", "box-side-detour")
print(case_input.scene.name, case_input.start_q, case_input.goal_tcp_pose, dict(case_input.constraints))
```

- `case_input()`은 장면, 시작 관절 상태, 목표 TCP Pose, 요청 제약만 준다. 플래너 비교에는 이것만 입력으로 쓴다.
- `case_reference()`는 참조 목표 관절 상태, 참조 경로, 검증·승인 기록 위치를 준다. 검증·재생용이며 플래너 입력이 아니다.
- 파일이나 해시가 맞지 않는 사례는 `case.error`에 이유가 있고, 읽으려고 하면 그 오류가 난다.

**앱에서 실행** — Core 서비스를 켜고 Windows 앱을 연다. 앱을 여는 명령은
[quickstart §4](../specs/005-benchmark-case-generation/quickstart.md)에 있다.

```bash
PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/default.yaml  # 공식 사례만
PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/review.yaml   # 검토 목록도 함께
```

두 설정은 `benchmark.show_review` 값만 다르다. 검토 목록을 켜면 후보가 "승인 대기"로 보인다. 지금은 후보가 없어 두 설정의 목록이 같다.

**다시 검증** — 저장된 검증 기록과 대조한다. 29개에 약 5분 걸린다.

```bash
PYTHONPATH=core:benchmark $PY -m motionlab_casegen revalidate-catalog benchmark/catalog.yaml
```

형식은 [카탈로그 형식](../specs/005-benchmark-case-generation/contracts/catalog-format.md), 사례 제작과 전체 검증 절차는
[quickstart](../specs/005-benchmark-case-generation/quickstart.md)를 따른다.

## 과거 증거

`e01_v6/`(변환 자산)와 `motionlab_benchmark/`(변환·재검증 도구)는 이전 단계의 과거 증거이며 공식 실행에 쓰지 않는다. 설명은
[`e01_v6/README.md`](e01_v6/README.md)에 있다.
