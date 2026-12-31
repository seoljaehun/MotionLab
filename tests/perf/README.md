# Core 비교 도구

변경 전 공식 Core와 후보 소스를 독립 프로세스에서 비교한다. pytest 수집 대상은 아니며
독립 기준값 시험과 함께 사용한다.

- 기능 비교 및 배치 준비: [quickstart §4](../../specs/004-core-optimization/quickstart.md#4-변경-전후-기능-비교와-benchmark-재검증-spec-sc-003-sc-004)
- 성능 비교 절차: [quickstart §6](../../specs/004-core-optimization/quickstart.md#6-성능-비교-spec-sc-006-sc-007)
- 비교 규칙: [perf-comparison.md](../../specs/004-core-optimization/contracts/perf-comparison.md)
- 메모리 관문: `memdiag.py --judge`(spec FR-022 메모리 관문 재판정). 진단은 `memdiag.py --summarize`, 대체된 기준의
  재현은 `memory.py`. 명령은 quickstart §6에 있다.

기존 배치를 덮어쓰지 않는다. 결과는 `runs/perf/<batch-id>/`에 저장한다.

## 고정 입력

측정 경로와 장면은 `benchmark/e01_v6/`의 E01 변환 자산으로 고정돼 있다. 4단계 측정을 같은 입력으로 재현하기 위한 것이며 공식 실행
참조가 아니다. 공식 Benchmark는 `benchmark/catalog.yaml`이다.
