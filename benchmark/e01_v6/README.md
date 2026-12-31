# E01 v6 변환 자산 — 과거 증거

이 폴더는 2단계에서 E01 v6 원본을 변환하고 재검증한 **과거 증거**다. **공식 실행에 쓰지 않는다.** 공식 Benchmark는
[`../catalog.yaml`](../catalog.yaml)이다.

- 이 README 외의 파일은 고치거나 지우지 않는다(`docs/decisions.md DEC-005`). 파일별 SHA-256은
  [`e01-preserved.sha256`](../../specs/005-benchmark-case-generation/validation/e01-preserved.sha256)에 있고,
  `tests/unit/test_e01_active_refs.py`가 대조한다.
- 지금 이 자산을 읽는 것은 변환·재검증 도구(`../motionlab_benchmark/`)와 그 시험, 4단계 성능 측정 재현 도구(`tests/perf/`)뿐이다.

관련 기록:

- 변환·재검증: [2단계 명세](../../specs/002-benchmark-path-execution/spec.md),
  [재검증 기록](../../specs/002-benchmark-path-execution/phase-8-revalidation.md)
- 공식 사례 교체: [E01 참조 조사와 처리 결과](../../specs/005-benchmark-case-generation/validation/e01-inventory.md)
