# Core 최적화 완료 보고 (core-optimization)

- 작성일: 2026-12-18 (KST). 2026-12-19 메모리 재판정(T037)으로 최종 판정 갱신.
- 2027-01-01 공식 Benchmark로 성능을 다시 측정했고 판정은 `PASS`다([official-benchmark.md](official-benchmark.md)). 아래 수치는 E01 입력으로 잰 값이다.
- 2027-01-01 재측정 뒤 이전 측정 원본(`runs/`), 게시 요약(`baseline/core-optimization/`의 `phase7-*`, `memdiag-*`), 사전 실험 원본(`experiment/core-optimization/`),
  `tests/perf/memory.py`를 지웠다(사용자 승인). 4단계 문서에 적힌 그 경로는 더 열 수 없다. 게시 요약과 `memory.py`는 커밋 `cdc9df561`에 있고, 사전 실험의 결론은 [preliminary-experiments.md](preliminary-experiments.md)에 있다. 결과 요약 폴더는 그 뒤 `baseline/`에서 `records/`로 바꿨다.
- 기준: `3dc47cc7176bed7199d2fe15bbf565b30f7e3571` (E11 기준 `fccf01c`와 공식 소스 동일, [preflight.md](preflight.md) T001).
- 승인 후보: `dacc22eeb5989906ae62769765935280f72ba46c` (E05 + E06 + E08-A, Phase 6 통합 회귀 승인 커밋).
- Phase 8 확인 시점 HEAD: `974aa3302`. `git diff dacc22eeb HEAD -- core configs visualization benchmark`는 비어 있다. 이후
  변경은 `tests/perf/`의 측정 도구와 그 시험뿐이다.

## 최종 판정: `PASS` (2026-12-19 메모리 재판정 뒤)

[data-model §3.5](../data-model.md#35-final-verdict) 기준이다. 지연·CPU·기능·회귀 관문은 모두 통과했다. 2026-12-18에는 메모리 배치
`phase7-memory-20261218`의 Warm 7조건 중 2조건이 당시 메모리 관문에 미달해 `FAIL`로 판정했다. 이후 원인 진단
([memory-diagnosis.md](memory-diagnosis.md), T036)에서 사용 중 메모리는 base·후보가 같고 미달은 워커 간 trim 뒤 RSS 차이로
설명됨을 확인했다. 2026-12-19 사용자 결정으로 메모리 관문의 지표와 반복을 바꿨다(허용 폭은 유지). 새 기준은 측정 전에 확정하고
커밋했다(`ea43fbabc`). 그 기준으로 판정한 `phase7-memory-rejudge-20261219`에서 Warm 7조건이 모두 통과했다(§4.4). 이전 `FAIL`
판정과 미달 배치 기록은 지우지 않았다. 메모리 기준을 결과를 본 뒤 세 번 다시 정했다는 점은 한계로 남긴다(§6).

| 관문 | 결과 | 근거 |
| --- | --- | --- |
| 동등성(SC-002, SC-003) | 통과 | Phase 3–5 변경별 비교 차이 0, 공개·내부 Pose 오차 비트 동일 |
| Ubuntu 전체 시험(SC-001) | 통과 | Phase 6 1,435/1,435, Phase 8 1,457/1,457 |
| Benchmark(SC-004) | 통과 | 36사례 MATCH 28 / MISMATCH 8, 차이 0 (Phase 6, Phase 8) |
| 실제 Windows(SC-005) | 통과 | 23/23, 두 번 (Phase 6, Phase 8) |
| 대표 p50 개선 ≥10%(SC-006) | 통과 | 본 배치·독립 재확인·대상 재확인 모두 |
| 11조건 p95 악화 ≤5%(SC-006) | 통과 | 두 배치 모두 11조건 p95 감소 |
| 11조건 CPU p50 증가 ≤5%(SC-007) | 통과 | 두 배치 모두 11조건 CPU 감소 |
| 메모리(SC-007) | 통과 | 재판정 배치 Warm 7조건 (1)·(2) 모두 통과(§4.4). 이전 기준 배치 `phase7-memory-20261218`은 미달 기록으로 남김 |
| 공개 계약 무변경(SC-008) | 통과 | T023, Phase 8 재확인 |
| 재현 가능한 기록(SC-009) | 통과 | 배치별 `commands.txt`, quickstart 절차를 Phase 8에서 실제 실행해 확인 |

## 1. 시험 수와 결과

| 시험 | 시점 | 수집 | 통과 | 실패 | skip | 비고 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Ubuntu 전체, 변경 전(T003) | `3dc47cc` | 1,359 | 1,358 | 1 | 0 | `test_silent_connection_gives_way_to_another_app` 간헐 실패, 개별 재확인 통과 |
| 세 변경의 새 시험 | Phase 3–5 | 76 | 76 | 0 | 0 | 충돌 14, 회전 24, Pose 오차·물리 38 |
| Ubuntu 전체(T020) | `dacc22eeb` | 1,435 | 1,435 | 0 | 0 | 1,359 + 76, 241초 |
| 성능 집계·메모리 판정 식 시험 | Phase 7 | 22 | 22 | 0 | 0 | `tests/unit/test_perf_summarize.py` |
| Ubuntu 전체(quickstart §3) | `974aa3302` | 1,457 | 1,457 | 0 | 0 | 1,435 + 22, 212초, 종료 코드 0 |
| 세 변경 관련 시험(quickstart §2) | `974aa3302` | 85 | 85 | 0 | 0 | 새 시험 세 파일과 `test_replay_physics.py` |
| 실제 Windows 전체(T022) | `dacc22eeb` | 23 | 23 | 0 | 0 | `runs/windows/20261218T091223.885119Z/` |
| 실제 Windows 전체(quickstart §5) | `974aa3302` | 23 | 23 | 0 | 0 | `runs/windows/20261218T141441.237930Z/`, 396초 |

Phase 8 Ubuntu 기록: `records/core-optimization/pytest/20261218T140947Z-b79d05/summary.csv`.

변경 전 기준(T003)은 단일 전체 세션에서 1,359개가 모두 통과한 결과를 얻지 못했다. 실패 1건은 E11에도 간헐 실패 이력이 있는
시험이다. 변경 후 두 번의 전체 실행에서는 이 시험도 통과했다. 원인은 확인하지 않았다.

**미실행**: Phase 8에서는 본 배치, 독립 재확인, 메모리 배치를 다시 측정하지 않았다. 이 세 배치는 측정 도구가 바뀐 뒤 같은 후보
`dacc22eeb`로 Phase 7에서 측정했고, 그 뒤 Core는 바뀌지 않았다. quickstart §6의 명령은 pilot 배치
`phase8-quickstart-pilot-20261218`(11조건 각 1쌍, 판정에 쓰지 않음)로 동작만 확인했다.

## 2. 동등성 ([equivalence.md](equivalence.md))

| 단계 | 변경 | 새 시험 | 비교 차이 |
| --- | --- | --- | --- |
| Phase 3 | E05 충돌 결과 객체 선택 생성(`collision.py`) | 14개, 반영 전 4개 예상 실패 → 반영 후 통과 | 진단·11조건 재생 0 |
| Phase 4 | E06 회전 유효성 검사(`transforms.py`) | 24개, 반영 전 1개 예상 실패 → 반영 후 통과 | 진단·11조건 재생 0 |
| Phase 5 | E08-A 공유 Pose 오차 계산(`transforms.py`, `replay.py`) | 38개, 반영 전 37개 예상 실패 → 반영 후 통과 | 진단(Pose 오차 219쌍 비트 비교)·11조건 재생 0 |

## 3. 회귀 ([regression.md](regression.md))

- **기능·Benchmark 비교**: T021 `phase6-regression-20261218`, Phase 8 `func-phase8-20261218`(후보 `HEAD`) 모두 진단, 11조건 재생,
  Benchmark 36사례의 차이가 0이다. 두 비교 모두 MATCH 28 / MISMATCH 8이며, 기존 MATCH 손실·신규 불일치·기대 충돌 누락은 0이다.
  Benchmark 원본 25개의 SHA-256은 측정 전후와 보호 사본에서 같다.
- **Windows 정량 지표(Phase 8 실행)**: 승인 경로 갱신률 최저 28.2 Hz(기준 ≥20), 명령 반영 최대 0.172 s(≤0.5), 연결 단절 표시
  최대 2.035 s(≤2.5), TCP 위치 오차 1.69e-16 m, 회전 오차 7.21e-16 rad(≤1e-6). 갱신을 일부러 늦춘 시험의 9.4–9.5 Hz는 기준
  대상이 아니다.
- **공개 계약**: `git diff --stat 3dc47cc -- configs core/motionlab_core/contracts.py core/motionlab_core/errors.py
  core/motionlab_protocol visualization` 출력 없음. `core/` 변경은 `collision.py`, `replay.py`, `transforms.py` 세 파일이다(T023,
  Phase 8 재확인).
- **계약 문서 일치(T033)**: 아래 §7.

## 4. 성능 ([performance.md](performance.md))

### 4.1 지연·CPU — 본 배치와 독립 재확인

| 조건 | p50 개선 본 / 재확인 | p95 변화 본 / 재확인 | CPU p50 변화 본 / 재확인 |
| --- | ---: | ---: | ---: |
| **W-K-CYL** | +54.8% / +54.4% | −57.4% / −49.7% | −54.7% / −54.0% |
| **W-P-CYL** | +26.3% / +27.6% | −26.4% / −26.0% | −26.7% / −27.4% |
| W-K-FREE | +37.3% / +37.1% | −38.8% / −24.6% | −39.1% / −39.1% |
| W-K-BOX | +48.8% / +50.4% | −48.1% / −44.6% | −50.0% / −50.0% |
| W-K-EDGE | +51.7% / +48.7% | −48.4% / −48.7% | −50.0% / −50.0% |
| W-P-FREE | +26.0% / +25.0% | −29.2% / −10.0% | −26.5% / −25.1% |
| W-P-BOX | +27.0% / +25.0% | −27.1% / −23.3% | −27.3% / −25.2% |
| C-K-FREE | +7.9% / +7.2% | −2.6% / −10.5% | −4.6% / −4.5% |
| C-K-CYL | +23.2% / +23.4% | −22.0% / −22.5% | −15.3% / −15.6% |
| C-P-FREE | +14.0% / +13.9% | −13.8% / −13.1% | −9.9% / −10.0% |
| C-P-CYL | +19.2% / +18.6% | −18.3% / −17.7% | −15.2% / −14.5% |

- 배치: 본 `phase7-main-b-20261218`, 재확인 `phase7-recheck-20261218`. 각 11조건 × 40쌍, 무효 0, 440쌍 모두 `result_digest`가
  일치한다.
- 대상 재확인 `phase7-target-20261218`: 재확인 배치에서 p95 변화 CI 상한이 +5%를 넘은 W-K-FREE(+9.2%), W-P-FREE(+5.7%)와 대표
  두 조건을 40쌍씩 측정했다. 네 조건 모두 통과했다(W-K-CYL +54.9%, W-P-CYL +28.4%).
- 대표 외 조건 중 p50이 5% 이상 나빠진 조건은 없다(교차 영향 없음).

### 4.2 메모리 — `phase7-memory-20261218`

Warm 7조건, 비교군별 새 워커, 준비 3회 뒤 측정 요청 300회, 25회마다 `malloc_trim(0)` 직후 RSS를 기록했다. 무효 0, 기능 불일치 0.

| 조건 | base `trim_rss` 50→300 MB | 후보 50→300 MB | (1) 증가 ≤ base + 5 MB | (2) 후보 300 ≤ base × 1.05 |
| --- | --- | --- | --- | --- |
| W-K-FREE | 131.2→131.3 | 131.2→133.2 | 통과 | 통과 |
| W-K-BOX | 132.4→132.5 | 141.5→142.2 | 통과 | **미달** (142.2 > 139.1, base 대비 +7.3%) |
| W-K-CYL | 130.3→132.4 | 131.6→132.0 | 통과 | 통과 |
| W-K-EDGE | 131.3→131.4 | 128.2→135.4 | **미달** (+7.2 > +5.1) | 통과 |
| W-P-FREE | 129.3→131.6 | 132.0→132.1 | 통과 | 통과 |
| W-P-BOX | 132.0→132.2 | 130.8→130.9 | 통과 | 통과 |
| W-P-CYL | 129.8→132.0 | 130.6→132.1 | 통과 | 통과 |

관찰(판정에 쓰지 않음): 두 미달 조건 모두 후보 RSS가 한 번 계단식으로 오른 뒤 300회까지 그대로 유지됐다. W-K-BOX는 요청
25–125회 사이에 137.5→142.2 MB, W-K-EDGE는 요청 225–250회 사이에 131.2→135.4 MB였다. 요청 수에 비례해 계속 늘지는 않았지만,
원인은 확인하지 않았다.

### 4.3 메모리 기준의 경위

메모리 기준은 측정 결과를 본 뒤 사용자 결정으로 두 번 바뀌었다. 기록은 지우지 않았다.

1. 처음 기준(후보 워커의 40번째 요청 뒤 RSS가 준비 직후 대비 ≤5%)으로 판정한 `phase7-main-20261218`: 미달.
2. 갱신 기준(요청 1–10번째 대비 31–40번째 p50 증가율을 base와 비교)으로 판정한 `phase7-main-b-20261218`,
   `phase7-recheck-20261218`: 둘 다 미달. 미달 조건은 배치마다 달랐다. 워커 종료 직전 trim 뒤 RSS는 base와 후보의 차이가
   4 MB 이하였다.
3. 재확정 기준(trim 직후 RSS의 300회 추이, 미달 시 `FAIL` 확정)으로 판정한 메모리 배치: 미달(§4.2).
4. 진단(T036) 뒤 재판정 기준(사용 중 메모리 `mallinfo2`, 비교군별 워커 3개 중앙값, 허용 폭 유지)으로 판정한
   `phase7-memory-rejudge-20261219`: 통과(§4.4).

1·2의 배치는 지연·CPU 판정에는 그대로 쓰고, 메모리 값은 진단 기록으로만 남겼다.

### 4.4 메모리 재판정 — `phase7-memory-rejudge-20261219` (T037)

Warm 7조건 × 비교군별 새 워커 3개 × 준비 3회 + 요청 300회, 50회마다 `gc.collect()`·`malloc_trim(0)` 뒤 `in_use(n)`을 기록했다.
워커 42개 모두 정상 종료했다. 도구 커밋은 `ea43fbabc`이고, 미커밋 변경은 없었다. 모든 조건에서 워커 3개 중앙값 `in_use(300)`은
base·후보 모두 67.83 MB였고, `in_use(300) − in_use(50)`은 두 비교군 모두 +0.00–+0.03 MB였다. trim 뒤 RSS(진단) 중앙값 차이는
W-K-BOX의 +4.0 MB(132.4→136.4)가 가장 컸고, 나머지 조건은 ±0.4 MB 안이었다. 게시 요약:
`baseline/core-optimization/phase7-memory-rejudge-20261219/judge.md`.

## 5. E11 대비 차이

| 항목 | E11 | 이 기능 | 비고 |
| --- | --- | --- | --- |
| E08-A 구현 | `_pose_error_poses`가 공개 `pose_error`의 산술 32줄을 따로 가짐 | 공유 계산식 `_hamilton`·`_pose_error_values`를 공개·내부 경로가 함께 씀(research R3) | 산술 중복 제거. 공개·내부 비트 동일 시험이 공식 시험에 포함됨 |
| W-P-CYL p50 개선 | +28.6 / +28.8 / +28.1% | +26.3 / +27.6 / +28.4% | 공유 계산식으로도 E11 수준을 유지했다. E08-A 단독 효과는 따로 재지 않았다 |
| W-K-CYL p50 개선 | +63.3 / +65.2 / +64.1% | +54.8 / +54.4 / +54.9% | 후보 p50은 비슷하다(E11 약 300 ms, 이 기능 약 280 ms). base p50이 E11보다 낮다(822 ms → 619 ms). 원인은 확인하지 않았다 |
| 메모리 | 요청 직후 RSS, 같거나 낮고 지속 상승 없음으로 서술 | 별도 메모리 배치에서 trim 직후 RSS로 판정, 2조건 미달 | E11에는 이 기능과 같은 메모리 관문이 없었다 |
| 측정 범위 | Warm·Cold·API 단위·프로파일 함께 | Warm·Cold만, 메모리는 별도 배치 | 지연 배치 소요가 E11 약 1시간 30분에서 약 20분으로 줄었다 |
| Ubuntu 시험 | 1,359 | 1,457 | 새 동등성 시험 76개와 측정 식 시험 22개 |
| Benchmark·Windows | MATCH 28 / MISMATCH 8, 23/23 | 같음 | |

## 6. 한계

- 메모리 기준은 측정 결과를 본 뒤 세 번 다시 정했다(§4.3). 마지막 재판정 기준은 진단 결과를 근거로 측정 전에 확정·커밋했고,
  허용 폭(5 MB, 1.05배)은 바꾸지 않았다. 지연·CPU 기준은 처음 확정한 대로 썼다.
- 메모리 관문 지표 `mallinfo2`는 MuJoCo·NumPy가 `mmap`으로 직접 잡은 메모리를 세지 않는다. trim 뒤 RSS는 진단으로만 기록했고,
  W-K-BOX에서 후보 중앙값이 4.0 MB 높았다.
- 메모리 재판정은 요청 300회까지만 확인했다. 장시간 실행에서의 추이는 확인하지 않았다.
- 측정 환경은 WSL2의 노트북(i5-10210U, 4 논리 CPU, RAM 약 2.8 GiB, 전원 구성 균형 조정, AC 연결)이다. 온도는 재지 않았다. 측정 중 다른 작업은 하지
  않았다.
- 변경 전 기준(T003)에는 기존 간헐 실패 1건이 있다(§1).
- W-K-CYL 개선율이 E11보다 낮은 원인(base가 빨라진 이유)은 확인하지 않았다.

## 7. 계약 문서 일치 (T033)

다음 문서의 서술과 바뀐 세 파일의 docstring·주석이 여전히 일치함을 확인했다. 의미가 바뀐 곳은 없다.

| 문서 | 확인한 서술 | 코드 |
| --- | --- | --- |
| `specs/001-core-foundation/contracts/collision-policy.md` §단일 상태 판정 | 비유한 거리 → `INCOMPLETE`(`NON_FINITE_DISTANCE`), `d ≤ margin` 쌍을 `violations`로 보고, 최소 거리 쌍과 정책을 항상 담음 | `_check_locked` docstring과 구현, `collision.py` 모듈 docstring |
| `specs/001-core-foundation/data-model.md` | 실수 배열 float64 읽기 전용, Quaternion 노름 1 ± 1e-9, `min_distance`·`violations` 정의 | `_pair_distance`가 기존 `PairDistance` 생성자를 거침, `_ROTATION_TOL = QUAT_NORM_TOL`, `_EYE3` 읽기 전용 |
| `specs/001-core-foundation/contracts/core-api.md` §공통 수학 | `quat_multiply(a, b)`, `pose_error(a, b)` 최소 상대 회전각, q와 −q 같음 | 공개 시그니처·docstring 그대로, `_hamilton`·`_pose_error_values`는 내부 함수 |
| `specs/002-benchmark-path-execution/contracts/replay-api.md` | 물리 tick의 TCP 오차 기록 | `_physics_tick`이 `_pose_error_poses`로 같은 값 계산 |
| `specs/002-benchmark-path-execution/contracts/replay-config-and-records.md` | `tcp_pos_err_m`, `tcp_rot_err_rad`, `max_tcp_*` 열 | 기록 형식 무변경, 11조건 기록 차이 0 |

## 8. quickstart 확인 (T034)

Phase 8에서 [quickstart.md](../quickstart.md)를 §1부터 실제로 실행했다.

| 절 | 결과 | 문서 수정 |
| --- | --- | --- |
| §1 반영 전 확인 | diff 없음, 해시 일치. 두 `--check`는 반영 뒤라 실패하고, 역방향 `--check -R`은 통과 | 반영 뒤에는 역방향 확인을 쓰라는 안내 추가 |
| §2 새 시험 | 85개 통과 | 없음 |
| §3 Ubuntu 전체 | 1,457개 통과 | 참고 수집 수와 소요 추가 |
| §4 기능·Benchmark 비교 | `func-phase8-20261218` 차이 0 | 없음 |
| §5 Windows | 23/23 통과 | 소요와 실행 주의 추가 |
| §6 성능 비교 | pilot 배치로 명령 동작 확인. 같은 배치에서 pilot 뒤 `main`은 `batch already measured`로 거부됨(종료 코드 2) | 측정마다 새 배치로 시작하도록 고침. 대상 재확인·메모리 배치 명령 추가, 소요를 실측값으로 바꿈 |
| §7 공개 계약 | 출력 없음, 변경 파일 세 개 | 없음 |

## 9. docflow 수정 안내

docflow 문서는 고치지 않았다. docflow Update로 다음을 반영하도록 안내한다.

| 문서 | 현재 | 반영할 내용 |
| --- | --- | --- |
| `docs/requirements.md §미결정` 정량 수용 기준 | 4단계 성능 기준은 Spec Kit 문서에서 시험 전에 확정한다고 적혀 있음 | 4단계 기준이 `specs/004-core-optimization/spec.md` FR-022로 확정됨. 메모리 기준은 측정 중 사용자 결정으로 두 번 다시 정해짐(§4.3) |
| `docs/roadmap.md` 4단계 진행 상태 | 예정 | 최종 판정 `FAIL`이므로 완료가 아님. 상태 표기(예: 진행 중, 보류)와 다음 방향은 사용자가 정함 |
| `docs/requirements.md`, `docs/roadmap.md`의 E11 링크 | `experiment/core-optimization/e11-integration-validation/RESULTS.md` | `experiment/`는 Git 미추적이라 저장소만 받은 사람에게는 링크가 깨짐. 추적 여부나 링크 처리 방식을 정해야 함 |

## 10. 다음 결정이 필요한 것

2026-12-19 재판정으로 최종 판정은 `PASS`다. 004 브랜치를 `main`에 반영할지는 사용자가 정한다. docflow 수정 안내(§9)는 그대로다.
