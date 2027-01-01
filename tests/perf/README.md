# Core 비교 도구

변경 전 공식 Core와 후보 소스를 독립 프로세스에서 비교한다. pytest 수집 대상은 아니며
독립 기준값 시험과 함께 사용한다.

- 기능 비교 및 배치 준비: [quickstart §4](../../specs/004-core-optimization/quickstart.md#4-변경-전후-기능-비교와-benchmark-재검증-spec-sc-003-sc-004)
- 성능 비교 절차: [quickstart §6](../../specs/004-core-optimization/quickstart.md#6-성능-비교-spec-sc-006-sc-007)
- 비교 규칙: [perf-comparison.md](../../specs/004-core-optimization/contracts/perf-comparison.md)
- 메모리 관문: `memdiag.py --judge`(spec FR-022 메모리 관문 재판정). 진단은 `memdiag.py --summarize`. 명령은 quickstart §6에 있다.

기존 배치를 덮어쓰지 않는다. 결과는 `runs/perf/<batch-id>/`에 저장한다.

## 고정 입력

측정 경로와 장면은 공식 Benchmark 사례다(`common.py`의 `PATHS`, `CONDITIONS`): 장애물 없는 이동, 상자 우회, 원기둥 우회, 기대 충돌,
장애물이 많은 공간.
`--benchmark`는 비교군마다 공식 카탈로그 전체를 다시 검증하고 새 기록끼리 대조한다. 비교하는 두 커밋에 모두 공식 카탈로그가 있어야 한다.

최적화 전후 비교는 `prepare.py --base <커밋> --base-core-from 3dc47cc --candidate <커밋>`으로 준비한다. base 사본에서 최적화가 바꾼
파일 3개(`common.py`의 `OPTIMIZED_FILES`)만 4단계 이전 내용으로 되돌리고, 두 사본의 차이가 그 3개뿐인지 확인한다.

이 입력으로 잰 4단계 최적화의 결과는 [공식 Benchmark 재측정](../../specs/004-core-optimization/validation/official-benchmark.md)에 있다.
[완료 보고](../../specs/004-core-optimization/validation/completion-report.md)의 이전 측정값은 E01 입력으로 잰 값이라 직접 비교하지 않는다. 그 측정을 그대로 재현하려면 커밋 `deb9bfbef`를 따로 체크아웃해 그 안의 도구를 쓴다.
