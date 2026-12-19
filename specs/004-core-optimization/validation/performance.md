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

`phase7-main-20261218`은 처음 메모리 기준으로 판정한 미달 기록으로 남긴다. 메모리 기준은 2026-12-18 사용자 결정으로
갱신했다(spec FR-022·SC-007, contracts/perf-comparison.md §통계와 판정). 아래 두 배치는 갱신한 기준으로 판정한다.

## T029 — 본 배치(갱신 기준) `phase7-main-b-20261218`

요약: [baseline/core-optimization/phase7-main-b-20261218/summary.md](../../../baseline/core-optimization/phase7-main-b-20261218/summary.md).
측정은 20:48–21:06(KST)에 했다. `prepare.py`부터 새로 시작했고 측정 중에는 다른 작업을 하지 않았다.

| 관문 | 결과 |
| --- | --- |
| 쌍 수·기능 | 11조건 40/40, 무효 0, 440쌍 `result_digest` 일치 |
| p50(대표) | W-K-CYL +54.8% [+54.1, +55.4], W-P-CYL +26.3% [+25.7, +26.8] — 통과 |
| p95 | 11조건 모두 개선(−2.6% ~ −57.4%) — 통과 |
| CPU | 11조건 모두 감소 — 통과 |
| 메모리 | **미달**: (1) W-K-BOX(후보 +18.6% / base +3.0%), W-K-EDGE(+19.3% / +5.2%), W-P-BOX(+10.1% / +2.1%), (2) W-P-FREE·W-P-BOX |

대상 재확인 조건 없음, 교차 영향 없음.

## T030 — 독립 재확인 `phase7-recheck-20261218`

요약: [baseline/core-optimization/phase7-recheck-20261218/summary.md](../../../baseline/core-optimization/phase7-recheck-20261218/summary.md).
새 배치·새 사본·새 워커로 21:06–21:24(KST)에 측정했다.

| 관문 | 결과 |
| --- | --- |
| 쌍 수·기능 | 11조건 40/40, 무효 0, 440쌍 `result_digest` 일치 |
| p50(대표) | W-K-CYL +54.4% [+54.1, +54.9], W-P-CYL +27.6% [+26.3, +28.1] — 통과 |
| p95 | 11조건 모두 개선 — 통과 |
| CPU | 11조건 모두 감소 — 통과 |
| 메모리 | **미달**: W-K-BOX(후보 +16.9% / base +2.9%), W-P-BOX(+20.7% / +4.5%), W-P-CYL(+36.5% / +14.9%), 세 조건 모두 (1)·(2) 미달 |

대상 재확인 조건: W-K-FREE·W-P-FREE (b: p95 변화 95% CI 상한 +9.2%·+5.7%). 대상 재확인 대상은 이 두 조건과 대표 두 조건이다.

## 메모리 미달 관찰(진단, 판정에 쓰지 않음)

- 미달 조건이 배치마다 다르다. 옛 기준 배치에서는 W-K-FREE·W-K-EDGE·W-P-CYL, 본 배치에서는 W-K-BOX·W-K-EDGE·W-P-FREE·W-P-BOX,
  재확인에서는 W-K-BOX·W-P-BOX·W-P-CYL이 미달했다. base도 조건에 따라 +10–22% 늘었다(옛 기준 배치 W-K-CYL, 본 배치 W-K-FREE·W-P-CYL,
  재확인 W-K-FREE·W-K-EDGE·W-P-CYL).
- 워커를 끝내기 직전 `malloc_trim(0)`을 부르면 두 배치 14개 워커 모두 RSS가 218–302 MB에서 127–140 MB로 줄었다.
  base와 후보의 차이는 조건마다 4 MB 이하였고, 후보의 최댓값은 140.2 MB(재확인 W-K-BOX)였다. 늘어난 RSS의 대부분은
  glibc 할당기가 돌려주지 않고 쥐고 있는 메모리로 보인다. 다만 이 진단은 요청 40회 뒤 한 시점의 값이므로 누수가 없다는
  증명은 아니다.

지연 배치(`phase7-main-b-20261218`, `phase7-recheck-20261218`)의 메모리 판정은 2026-12-18 사용자 결정으로 진단 기록이 됐다.
두 배치의 게시 요약에 남은 메모리 미달 표시는 그 당시 기준의 기록이므로 고치지 않는다. 메모리 관문은 아래 T035로 판정한다.

## T035 — 메모리 배치 `phase7-memory-20261218`

```bash
$PY tests/perf/prepare.py --batch phase7-memory-20261218 --base 3dc47cc --candidate dacc22eeb
$PY tests/perf/memory.py --batch phase7-memory-20261218
$PY tests/perf/memory.py --batch phase7-memory-20261218 --summarize --publish baseline/core-optimization/
```

요약: [baseline/core-optimization/phase7-memory-20261218/memory-summary.md](../../../baseline/core-optimization/phase7-memory-20261218/memory-summary.md).
도구는 커밋 `bf3f6efa5`에서 미커밋 변경 없이 실행했다. 측정은 21:52–22:47(KST), 약 55분 걸렸고 그동안 다른 작업은 하지 않았다.
측정 전 짧은 시험 `phase7-memory-probe-20261218`(7조건 × 25회, 387초)은 소요 시간 추정에만 썼다.

- 요청 300회 × 7조건 × 2비교군에서 무효 0, 기능 불일치 0이다.
- **메모리 관문: 미달.**
  - W-K-BOX: (2) 미달. 후보 `trim_rss(300)` 142.2 MB > base 132.5 MB × 1.05 = 139.1 MB.
  - W-K-EDGE: (1) 미달. 후보 증가 +7.2 MB > base +0.1 MB + 5 MB.
  - 나머지 5조건은 (1)·(2) 모두 통과했다.
- 사용자 결정(2026-12-18)에 따라 기준을 더 바꾸지 않는다. **메모리 관문 결과는 `FAIL`로 확정**한다.
- 관찰(판정에 쓰지 않음):
  - W-K-BOX 후보는 요청 25–125회 사이에 137.5 MB에서 142.2 MB로 오른 뒤, 300회까지 142.2 MB를 유지했다.
  - W-K-EDGE 후보는 요청 225–250회 사이에 131.2 MB에서 135.4 MB로 한 번 오른 뒤, 300회까지 그대로였다.
  - 두 조건 모두 계속 늘지 않고 한 번 오른 뒤 일정하게 유지됐다. 원인은 확인하지 않았다.

## T031 — 대상 재확인 `phase7-target-20261218`

대상: 독립 재확인에서 조건 (b)에 해당한 W-K-FREE(p95 변화 CI 상한 +9.2%)와 W-P-FREE(+5.7%), 그리고 대표 두 조건(W-K-CYL, W-P-CYL).
본 배치 `phase7-main-b-20261218`에는 해당 조건이 없었다. 새 배치에서 40쌍씩 한 번만 측정했고 메모리는 판정하지 않았다(T031).
측정은 22:48–22:54(KST)에 했다.

```bash
$PY tests/perf/bench.py --batch phase7-target-20261218 --stage main --pairs 40 --conditions W-K-FREE,W-P-FREE,W-K-CYL,W-P-CYL
$PY tests/perf/summarize.py --batch phase7-target-20261218 --publish baseline/core-optimization/
```

| 조건 | p50 개선 [95% CI] | p95 변화 [95% CI] | CPU p50 증가 | 판정 |
| --- | --- | --- | --- | --- |
| W-K-FREE | +37.1% [+36.4, +38.3] | −29.5% [−40.3, −4.3] | −39.1% | 통과 |
| W-P-FREE | +27.5% [+27.0, +28.0] | −28.5% [−31.7, −23.7] | −27.1% | 통과 |
| **W-K-CYL** | +54.9% [+54.3, +55.5] | −51.8% [−56.3, −46.8] | −54.5% | 통과 |
| **W-P-CYL** | +28.4% [+28.0, +28.9] | −27.0% [−30.0, −25.5] | −28.5% | 통과 |

160쌍 모두 기능 결과가 일치했고 무효 쌍은 없었다. 새로 재확인할 조건은 생기지 않았다. 재확인 배치의 CI 상한 초과는
대상 재확인에서 재현되지 않았다.

## Phase 7 판정 정리

| 관문 | 본 배치 | 독립 재확인 | 대상 재확인 | 메모리 배치(T035) | 메모리 재판정(T037) |
| --- | --- | --- | --- | --- | --- |
| p50·p95·CPU·기능 | 통과 | 통과 | 통과 | — | — |
| 메모리 | 진단만 | 진단만 | 판정 안 함 | 미달(대체된 기준) | **통과** |

2026-12-18에는 T035 미달로 `FAIL`이었다. 원인 진단(T036, [memory-diagnosis.md](memory-diagnosis.md)) 뒤 2026-12-19 사용자 결정으로
메모리 관문을 대체했고, 그 기준으로 판정한 T037이 통과했다(아래 T037 절). 현재 최종 판정은 `PASS`이며 근거와 한계는
[완료 보고](completion-report.md)에 있다.

## T037 — 메모리 재판정 `phase7-memory-rejudge-20261219` (2026-12-19)

- 기준: spec FR-022 메모리 관문 재판정(2026-12-19 사용자 결정, 커밋 `ea43fbabc`에서 측정 전 확정).
- 결과: Warm 7조건 모두 (1)·(2) 통과. 메모리 관문 **통과**. 워커 42개 정상 종료.
- 사용 중 메모리 중앙값 `in_use(300)`: 모든 조건에서 base·후보 67.83 MB. 증가 `in_use(300) − in_use(50)`: 두 비교군 +0.00–+0.03 MB.
- trim 뒤 RSS 중앙값(진단): W-K-BOX base 132.4 / 후보 136.4 MB, 나머지는 차이 ±0.4 MB 안.
- 게시 요약: `baseline/core-optimization/phase7-memory-rejudge-20261219/judge.md`. 최종 판정은 [completion-report.md](completion-report.md).
