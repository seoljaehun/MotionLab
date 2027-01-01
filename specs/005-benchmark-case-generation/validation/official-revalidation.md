# 공식 카탈로그 재검증 (T055)

- 실행: 2026-12-31 17:11–17:16 KST, 기준 커밋 `6e6a6a746`. `benchmark/catalog.yaml`·`review.yaml`은 바꾸지 않았다.
- 명령(저장소 루트, WSL): `PYTHONPATH=core:benchmark $PY -m motionlab_casegen revalidate-catalog benchmark/catalog.yaml`
- 결과: **29개 모두 MATCH, 차이 0**, 종료 코드 0. 대조 범위는 data-model §다시 검증할 때의 대조와 같다.
- 기록(Git 미추적): `runs/casegen/revalidate-20261231T081139Z/report.yaml`

| 유형 | 승인 사례 수 |
| --- | --- |
| `cluttered-space` | 2 |
| 나머지 9개 유형 | 각 3 |

- 검토 목록은 비어 있고, 모든 사례가 `approved`다. `approved_kinematic_only` 예외는 0건이다(SC-003).
- 구성·해시·대표 회피 사례의 의도는 `tests/integration/test_benchmark_official.py`가 계속 확인한다(SC-001, SC-002, SC-004).
