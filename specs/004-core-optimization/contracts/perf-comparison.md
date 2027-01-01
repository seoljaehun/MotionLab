# Contract: 변경 전후 비교와 성능 측정

> 비교군과 §조건의 표는 E01 입력으로 잰 2026-12 측정의 것이다. 지금 쓰는 비교군과 공식 Benchmark 조건 13개는
> [official-benchmark.md](../validation/official-benchmark.md) §1–§2에 있다. 측정 경계, 반복, 통계, 기록 형식은 그대로 쓴다. E11 원본과 `memory.py`는
> 2027-01-01에 지웠다.

측정 방식은 E11(`experiment/core-optimization/e11-integration-validation/README.md` §3–8, 로컬 근거)과 같다. 수용 기준은
spec FR-022다. 도구는 `tests/perf/`에 있다.

## 비교군

| 이름 | 소스 | 위치 |
| --- | --- | --- |
| `base` | 커밋 `3dc47cc` | `runs/perf/<batch-id>/src/base/` (`git archive`로 풂) |
| `candidate` | 세 변경을 반영한 실행 C의 커밋, 또는 중간 기능 확인용 `WORKTREE`(작업 트리 복사, `git diff HEAD` 해시 기록) | `runs/perf/<batch-id>/src/candidate/` |

판정에 쓰는 성능 배치(pilot 제외)와 통합 회귀 비교는 승인된 커밋만 후보로 쓴다. `WORKTREE`는 Phase 3–5의 중간 동등성 확인에만 쓴다.

두 사본은 같은 Python 인터프리터와 패키지를 쓰고, 각자 `PYTHONPATH=<사본>/core:<사본>/benchmark`로 독립 프로세스에서 실행한다.
배치마다 새로 푼다. 사본의 `core/`·`configs/` 파일 해시를 기록한다.

## 조건

경로 파일은 `benchmark/e01_v6/paths/`, 실행 설정은 `configs/replay/kinematic-example.yaml`·`physics-example.yaml`을 바탕으로
`path`·`collision_policy`·`tolerances`를 각 사본의 절대 경로로, `output_dir`를 `runs/perf/<batch-id>/raw/<variant>/<id>/`로
바꾼 것이다. 시간표·기록 설정은 바꾸지 않는다.

| ID | 경계 | 경로 | 모드 | 대표 |
| --- | --- | --- | --- | --- |
| W-K-FREE | Warm | `dev-free-long-simple-direct.yaml` | 기구학 | |
| W-K-BOX | Warm | `dev-obs-box-simple-via-1.yaml` | 기구학 | |
| W-K-CYL | Warm | `dev-obs-cyl-simple-via-1.yaml` | 기구학 | 기구학 대표 |
| W-K-EDGE | Warm | `edge-hit-obs-simple-direct.yaml` | 기구학(기대 충돌) | |
| W-P-FREE | Warm | `dev-free-long-simple-direct.yaml` | 물리 | |
| W-P-BOX | Warm | `dev-obs-box-simple-via-1.yaml` | 물리 | |
| W-P-CYL | Warm | `dev-obs-cyl-simple-via-1.yaml` | 물리 | 물리 대표 |
| C-K-FREE | Cold | `dev-free-long-simple-direct.yaml` | 기구학 | |
| C-K-CYL | Cold | `dev-obs-cyl-simple-via-1.yaml` | 기구학 | |
| C-P-FREE | Cold | `dev-free-long-simple-direct.yaml` | 물리 | |
| C-P-CYL | Cold | `dev-obs-cyl-simple-via-1.yaml` | 물리 | |

E11 작업량(참고, 실제 값은 매 실행 기록과 대조): Free 기구학 172표본·물리 1,855 step, Box 331·2,647, Cylinder 593·3,957,
Edge 315표본.

## 측정 경계

- **Cold**: 부모가 `python -m motionlab_core.replay_run --config <cfg>`를 시작하기 직전부터 자식 종료·회수까지. import·설정·
  compile·재생·기록·정리를 모두 포함. 자식의 CPU user/system과 peak RSS를 기록한다. OS 파일 캐시는 비우지 않는다.
- **Warm**: 비교군별 지속 워커에서 `load_replay_config` 진입부터 `execute_replay` 정상 반환과 요청 자원 정리까지. 워커 기동·
  import·준비와 워커 간 명령 전송 시간은 따로 기록한다. 요청 전후 CPU 시간과 RSS를 기록한다.
- 시간은 `time.perf_counter_ns()`의 원시 ns로 기록하고 반올림 전에 판정한다.

## 반복과 순서

| 단계 | 규모 |
| --- | --- |
| Warm 준비 | 비교군·조건마다 3회, 집계 제외 |
| pilot | 조건마다 1쌍 이상. 입력·출력·경계·기능 비교 확인. 판정에 쓰지 않음 |
| 본 배치 | 11조건 × 40쌍 |
| 독립 재확인 | 새 배치·새 사본·새 워커로 11조건 × 40쌍 |
| 대상 재확인 | 필요할 때만, 해당 조건과 두 대표 조건을 새 배치에서 40쌍씩 한 번 |

- 홀수 쌍은 base→candidate, 짝수 쌍은 candidate→base. 두 비교군을 병렬로 실행하지 않는다.
- 측정 중에는 pytest·Windows 시험·프로파일을 함께 돌리지 않는다. 배치 시작 전 양쪽에 같은 60초 안정화를 둔다.
- 측정 시작 후 반복 규모를 바꾸지 않는다.
- 배치 동안 전원 모드·AC 연결을 바꾸지 않고, 빌드·다운로드·다른 실험 같은 큰 작업을 하지 않는다. 클럭·우선순위·affinity·GC 설정은
  기본값 그대로 두고 강제 캐시 초기화나 인위적 부하를 주지 않는다. 배치 전후 `env-before.json`·`env-after.json`에 OS·WSL·Python·
  패키지 버전, CPU·affinity, RAM/swap, 전원 모드·AC, 부하 평균을 기록하고, 조회할 수 없는 항목은 `미측정`으로 적는다. 두 비교군은
  같은 배치 안에서 번갈아 실행하므로 이 조건을 함께 받는다.
- 데이터 손실·입력 불일치·계측 오류는 원시 기록을 남기고 사유를 적은 뒤 그 쌍을 양쪽 함께 집계에서 빼고 같은 방식으로 보충한다.
  유효한 느린 표본은 빼지 않는다.

## 통계와 판정

| 지표 | 식 |
| --- | --- |
| p50, p95 | `numpy.quantile(values, q, method="linear")` |
| p50 개선율 | `(base_p50 − cand_p50) / base_p50 × 100` |
| p95 악화율 | `(cand_p95 − base_p95) / base_p95 × 100` |
| 속도비 | `base_p50 / cand_p50` |
| CPU p50 증가율 | `(cand_cpu_p50 − base_cpu_p50) / base_cpu_p50 × 100`, 실행당 user+system |
| RSS 증가율(진단) | 지연 배치에서 `(late − early) / early × 100`, Warm 조건·비교군별. early는 측정 요청 1–10번째, late는 31–40번째 요청 직후 워커 RSS의 p50 |
| trim 증가량 | 메모리 배치에서 `trim_rss(300) − trim_rss(50)`, Warm 조건·비교군별 |
| 95% CI | 쌍 인덱스를 복원추출하는 bootstrap 5,000회, 고정 seed(배치 요약에 기록) |

- 관문(spec FR-022): W-K-CYL·W-P-CYL p50 개선율 ≥10%, 11조건 각각 p95 악화율 ≤5%, 아래 CPU 관문(지연 배치)과 메모리 관문(메모리 배치).
- 대상 재확인 조건: 어느 배치에서 다음 중 하나라도 해당하는 조건이 있을 때. (a) p95 악화율 >5%, (b) p95 악화율 95% CI 상한 >5%,
  (c) 대표 조건의 p50 개선율 95% CI 하한 <10%, (d) CPU p50 증가율 >5% 또는 그 95% CI 상한 >5%. 대상은 해당 조건과 두 대표 조건이다.
  상위 지연 표본(각 조건 상위 2쌍)의 시각·순서·양쪽 경과·CPU는 모든 배치에서 보고하되 재확인 조건으로 쓰지 않는다.
  대상 재확인이 통과해도 유효한 실패 배치 기록은 지우지 않는다. 결과가 상충하거나 원인을 확인하지 못하면 `HOLD`.
- 교차 영향: 대표가 아닌 9개 조건의 p50이 5% 이상 나빠지면 원인을 진단해 보고한다(관문 실패는 아님).
- CPU 관문: 조건마다 실행당 CPU 시간 `cpu_user_s + cpu_system_s`의 p50으로 `(cand − base) / base × 100 ≤ 5`. Cold는 자식 프로세스,
  Warm은 요청 전후 차이를 쓴다.
- 메모리 관문(2026-12-18 사용자 결정으로 재확정): 지연 배치와 별도의 메모리 배치(`tests/perf/memory.py`)에서 판정한다.
  Warm 7조건마다 비교군별 새 워커를 띄워 준비 3회(집계 제외) 뒤 측정 요청 300회를 보낸다. 두 워커의 요청은 지연 배치와 같이
  홀수 번째 base→candidate, 짝수 번째 candidate→base로 번갈아 보내고 병렬로 보내지 않는다. 각 워커의 25번째, 50번째, …, 300번째
  요청 직후 `malloc_trim(0)`을 부르고 그 직후 RSS를 `trim_rss(n)`으로 기록한다(trim 직전 RSS도 함께 기록). 조건마다
  (1) 후보 `trim_rss(300) − trim_rss(50)` ≤ base `trim_rss(300) − trim_rss(50)` + 5 MB, (2) 후보 `trim_rss(300)` ≤ base
  `trim_rss(300)` × 1.05를 모두 충족한다. MB는 1,024 KiB다. 요청마다 결과 기록을 확인하고 기능 결과를 대조한다.
  - 메모리 기준 재확정 이유(2026-12-18 사용자 결정): 지연 배치 3개(`phase7-main-20261218`, `phase7-main-b-20261218`, `phase7-recheck-20261218`)에서 처음 기준과 갱신 기준 모두 미달했으나, 미달 조건이 배치마다 달랐고 base 워커도 +10–22% 늘었다. 워커 종료 직전 `malloc_trim(0)` 뒤 RSS는 base·후보 차이가 조건마다 4 MB 이하였다. 지연 배치의 요청 직후 RSS는 후보의 메모리 사용이 아니라 glibc 할당기가 보유한 메모리를 재므로, trim 직후 RSS의 장기 추이로 판정한다. 이 기준에 미달하면 기준을 더 바꾸지 않고 `FAIL`로 확정한다.
  - 지연 배치의 요청 직후 RSS(`early`·`late`, 준비 직후, 워커 종료 직전 `malloc_trim(0)` 전후)는 진단으로만 기록한다. 이전
    기준으로 판정한 배치 기록은 미달 기록으로 그대로 둔다.
  - 갱신 이유: 처음 기준(후보 워커 `rss_after_40`이 `rss_after_prep` 대비 5% 이하)의 본 배치 `phase7-main-20261218`에서 후보
    +13–27%, base +11–23%가 함께 나왔고 요청별 RSS가 약 37 MB 단위로 오르내렸다. 단일 시점 값이 할당기 메모리 보유 변동에
    좌우되므로 구간 p50과 base 대비 비교로 바꿨다. 그 배치는 옛 기준 미달 기록으로 남긴다.
- 메모리 관문 재판정(2026-12-19 사용자 결정, 위 메모리 배치 기준을 대체, 도구 `tests/perf/memdiag.py --judge`): Warm 7개 조건마다 비교군별 새 워커 3개(한 번에 하나, 시작 비교군을 번갈아)로 준비 3회 뒤 측정 요청 300회를 보내고, 50회마다 `gc.collect()`·`malloc_trim(0)` 뒤 glibc `mallinfo2`의 `uordblks + hblkhd`(`in_use(n)`, n = 50, 100, …, 300)를 기록한다. 조건마다 워커 3개의 중앙값으로 (1) 후보 `in_use(300) − in_use(50)` ≤ base 같은 값 + 5 MB, (2) 후보 `in_use(300)` ≤ base `in_use(300)` × 1.05를 모두 충족한다(MB = 1,024 KiB). trim 뒤 RSS는 진단 기록으로만 남긴다. 미달하면 기준을 더 바꾸지 않고 `FAIL`로 확정한다.
  변경 이유: 진단 `memdiag-20261219`(validation/memory-diagnosis.md)에서 사용 중 바이트는 base·후보가 모든 워커에서 같았고(67.4–67.5 MB), trim 뒤 RSS는 같은 비교군 워커끼리도 최대 8 MB 달라 워커 1개의 trim 뒤 RSS가 워커 간 차이를 판정했다. 허용 폭(5 MB, 1.05배)은 바꾸지 않고 지표와 반복만 바꿨다. `mallinfo2`는 라이브러리가 `mmap`으로 직접 잡은 메모리를 세지 않는다(한계). `phase7-memory-20261218`은 미달 기록으로 둔다.
- p50·p95·CPU 관문은 지연 배치마다, 메모리 관문은 메모리 배치에서 판정한다.

## 기능 결과 정규화

모든 측정 실행과 기능 비교 실행에서 두 비교군의 기록을 다음 규칙으로 대조한다. 하나라도 다르면 기능 불일치다.

| 파일 | 비교 |
| --- | --- |
| `samples.csv`, `timeseries.csv`, `timetable.csv`, `contacts.csv` | 바이트 단위로 같아야 한다 |
| `summary.csv` | 아래 제외 열을 뺀 나머지 열이 문자열로 같아야 한다 |
| `config.yaml`, `run.log` | 비교하지 않는다(각 사본의 절대 경로를 담음). `config_sha256`은 각자 자기 파일과 일치하는지만 본다 |
| 종료 코드, 오류 코드 | 같아야 한다 |

**제외 열(메타데이터)**: `run_id`, 시작·종료 시각, 경과 시간·CPU·RSS 계측 열, Python·플랫폼·패키지 버전, Git commit·dirty,
`config_sha256`. 그 밖의 `summary.csv` 열(상태, 판정, 수용, 경로·정책 해시, 시간 설정, step·표본 수, 첫 무효 위치, 오차·
접촉 최대값, 최종 관절각, `resources_released` 등)은 모두 비교한다. 실행 C에서 실제 열 목록을 `tests/perf/records.py`에 상수로
두고 이 표와 맞는지 확인한다.

진단 비교(spec SC-003)는 같은 정규화를 API 수준 결과에 적용한다: 충돌 판정·최소 거리 쌍·위반 목록(순서 포함)·최근접점·미완료
사유, 회전 판정과 변환 결과, Pose 오차 값(비트 단위), 오류는 클래스·코드·필드·메시지.

## 기록 형식

`runs/perf/<batch-id>/` (Git 무시): `src/`, `config/`, `raw/<variant>/<condition>/`, `pairs.jsonl`(쌍별 값,
[data-model §3.3](../data-model.md#33-pair)), `env-before.json`, `env-after.json`, `logs/`.

`records/core-optimization/<batch-id>/` (커밋): `summary.json`(조건별 지표·CI·관문 판정, 무효·보충 기록, seed, 비교군 커밋·
해시, 환경), `summary.md`(사람이 읽는 표), `commands.txt`(재현 명령).
