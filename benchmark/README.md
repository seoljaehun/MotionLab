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

아래 `$PY`는 Ubuntu `motionlab` 환경의 Python이다. 저장소 루트에서 실행한다.

```bash
# 공식 사례를 제공하는 서비스(Windows 앱이 접속)
PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/default.yaml
# 저장된 검증 기록과 다시 대조(29개에 몇 분 걸림)
PYTHONPATH=core:benchmark $PY -m motionlab_casegen revalidate-catalog benchmark/catalog.yaml
```

형식은 [카탈로그 형식](../specs/005-benchmark-case-generation/contracts/catalog-format.md), 전체 절차는
[quickstart](../specs/005-benchmark-case-generation/quickstart.md)를 따른다.

## 과거 증거

`e01_v6/`(변환 자산)와 `motionlab_benchmark/`(변환·재검증 도구)는 이전 단계의 과거 증거이며 공식 실행에 쓰지 않는다. 설명은
[`e01_v6/README.md`](e01_v6/README.md)에 있다.
