# Core 최적화 성능 비교

- 기준: `3dc47cc7176bed7199d2fe15bbf565b30f7e3571`.
- 승인 후보: `dacc22eeb5989906ae62769765935280f72ba46c` (Phase 6 통합 회귀 승인 커밋).
- 규칙: [contracts/perf-comparison.md](../contracts/perf-comparison.md), 관문은 spec FR-022.
- 도구: `tests/perf/prepare.py`, `bench.py`, `worker.py`, `summarize.py`. 집계 식 시험 `tests/unit/test_perf_summarize.py` 15개 통과.

## 도구 구성에서 정한 것

- **Warm 워커 단위**: 조건마다 비교군별 새 워커를 띄운다. 준비 3회 직후 RSS(`rss_after_prep`)와 그 워커의 40번째 측정 요청
  직후 RSS(`rss_after_40`)가 조건별로 정확히 하나씩 정해지도록 하기 위해서다. 워커 기동·import 시간은 `workers.jsonl`의
  `startup_ns`, 명령 왕복은 쌍 기록의 `roundtrip_ns`로 따로 남는다.
- **배치 하나에 측정 하나**: pilot, 본 배치, 재확인은 각각 새 배치(`prepare.py`부터)로 한다(tasks T028–T031). `bench.py`는
  `pairs.jsonl`이 이미 있는 배치를 거부하고, `main` 단계는 `WORKTREE` 후보를 거부한다.
- **무효와 기능 불일치 구분**: 두 쪽의 `result_digest`가 같은데 기록 누락·명령 오류·작업량/판정 불일치가 있으면 무효 쌍으로
  양쪽을 함께 빼고 같은 순서 규칙으로 보충한다(최대 목표 쌍 수만큼). `result_digest`가 다르면 기능 불일치로 남겨 관문
  `functional`을 실패시킨다(data-model §3.3).
- **Cold 계측**: 부모가 `Popen` 직전부터 `os.wait4` 회수까지 재고, CPU와 peak RSS는 자식 rusage에서 읽는다. 측정 중 부모가
  자식을 폴링하지 않는다.
- **상위 지연 쌍**: 조건마다 두 쪽 경과 중 큰 값 기준 상위 2쌍을 보고한다(재확인 조건 아님).

## T028 — pilot

```bash
PY=/home/seolj/miniforge3/envs/motionlab/bin/python
$PY tests/perf/prepare.py --batch phase7-pilot-b-20261218 --base 3dc47cc --candidate dacc22eeb
$PY tests/perf/bench.py --batch phase7-pilot-b-20261218 --stage pilot
$PY tests/perf/summarize.py --batch phase7-pilot-b-20261218
```

첫 시도 `phase7-pilot-20261218`은 `prepare.py`의 환경 기록에서 PowerShell 출력(cp949)을 UTF-8로 읽다 실패해 측정 전에
멈췄다. `common.py`가 cp949로도 읽도록 고친 뒤 새 배치로 다시 했다. 실패한 배치는 지우지 않았다.

환경: 전원 구성 균형 조정, AC Online, 시작 부하 평균 0.17. 60초 안정화 뒤 Warm 조건마다 준비 3회 + 1쌍, Cold 1쌍.

| 조건 | 작업량(E11 대조) | 판정 | 기능 결과 | base ms | 후보 ms | 개선 |
| --- | --- | --- | --- | ---: | ---: | ---: |
| W-K-FREE | 172표본 일치 | VALID | 일치 | 223.0 | 143.7 | +35.6% |
| W-K-BOX | 331표본 일치 | VALID | 일치 | 414.0 | 203.6 | +50.8% |
| W-K-CYL | 593표본 일치 | VALID | 일치 | 890.8 | 306.7 | +65.6% |
| W-K-EDGE | 315표본 일치 | INVALID(기대 충돌) | 일치 | 395.0 | 201.5 | +49.0% |
| W-P-FREE | 1,855 step 일치 | PASS | 일치 | 997.6 | 749.0 | +24.9% |
| W-P-BOX | 2,647 step 일치 | PASS | 일치 | 1,449.9 | 1,033.6 | +28.7% |
| W-P-CYL | 3,957 step 일치 | PASS | 일치 | 2,135.6 | 1,582.6 | +25.9% |
| C-K-FREE | 172표본 일치 | VALID | 일치 | 1,195.6 | 1,010.1 | +15.5% |
| C-K-CYL | 593표본 일치 | VALID | 일치 | 1,488.3 | 1,188.0 | +20.2% |
| C-P-FREE | 1,855 step 일치 | PASS | 일치 | 1,836.0 | 1,685.1 | +8.2% |
| C-P-CYL | 3,957 step 일치 | PASS | 일치 | 3,037.6 | 2,371.1 | +21.9% |

- 측정 경계: 두 워커 모두 자기 사본의 `motionlab_core`를 import했다. Warm 명령 왕복과 측정 경과의 차이는 약 0.3–0.5 ms,
  워커 기동·import는 310–540 ms로 측정 경계 밖에 따로 기록됐다.
- 무효 쌍 0, 기능 불일치 0.
- **R3 위험 확인**: W-P-CYL 개선율 +25.9%로 10% 근처가 아니므로 본 측정을 진행한다(1쌍이라 판정에는 쓰지 않음).
- 예상 소요: Warm 쌍당 약 10.7초 × 43회(준비 포함), Cold 쌍당 약 13.8초 × 40회, 안정화·워커 기동 포함 배치당 약 20분.
  E11 추정(1시간 30분)보다 짧은 것은 E11 배치가 API 단위 측정과 프로파일을 함께 했기 때문이다.

## T029 — 본 배치 `phase7-main-20261218`

```bash
$PY tests/perf/prepare.py --batch phase7-main-20261218 --base 3dc47cc --candidate dacc22eeb
$PY tests/perf/bench.py --batch phase7-main-20261218 --stage main --pairs 40
$PY tests/perf/summarize.py --batch phase7-main-20261218 --publish baseline/core-optimization/
```

요약: [baseline/core-optimization/phase7-main-20261218/summary.md](../../../baseline/core-optimization/phase7-main-20261218/summary.md).
측정 18:43–19:02(KST), 측정 중 다른 작업 없음. 도구는 미커밋 상태로 실행했고 파일 해시는 `bench.json`의 `tools_sha256`에 있다.

| 관문 | 결과 |
| --- | --- |
| 쌍 수 | 11조건 모두 40/40, 무효·보충 0 |
| 기능 결과 | 440쌍 모두 `result_digest` 일치 |
| p50(대표) | W-K-CYL +53.7% [+53.5, +54.0], W-P-CYL +27.7% [+26.4, +28.4] — 통과 |
| p95 | 11조건 모두 악화 없음(최대 C-K-FREE −5.8%) — 통과 |
| CPU | 11조건 모두 감소(−4.6% ~ −54.7%) — 통과 |
| 메모리 | **미달**: 후보 워커 RSS 증가율 W-K-FREE +22.5%, W-K-CYL +13.4%, W-K-EDGE +20.6%, W-P-CYL +27.4% |

- 대상 재확인 조건: W-K-FREE(b: p95 변화 95% CI 상한 +39.6%). 교차 영향 없음.
- **메모리 미달 관찰**: base 워커도 같은 기준으로 W-K-FREE +20.4%, W-K-CYL +22.6%, W-K-EDGE +11.0%, W-P-CYL +20.6%,
  W-P-BOX +11.3%였다. 요청별 RSS는 단조 증가가 아니라 약 37 MB 단위로 올랐다 내려가기를 반복했다(예: 후보 W-K-FREE
  268→231→267 MB, 후보 W-K-CYL 최대 258 MB 뒤 239 MB). 누수보다는 할당기 메모리 보유 형태로 보이며 두 비교군에 공통이지만,
  관문(spec SC-007)은 후보 워커의 절대 증가율 ≤5%로 정의돼 있으므로 이 배치는 메모리 관문 미달이다.
