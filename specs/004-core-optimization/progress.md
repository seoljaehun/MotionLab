# Progress — 004-core-optimization

## 2026-12-18 · Claude Code · 실행 A specify 질문 대기
- 상태: 브랜치 `004-core-optimization`을 `main`(`3dc47cc`)에서 만들었다. 활성 기능은 `.specify/feature.json`(git 무시 대상)으로 004로 전환했다. spec 초안과 품질 체크리스트(13/16)가 미커밋이다.
- 착수 조건 확인: `fccf01c..3dc47cc` 사이 `core/`·`configs/`·`tests/`·`benchmark/`·`visualization/` 변경 없음. 통합 패치 SHA-256이 착수 문서 값과 같고 `git apply --check -p2`로 현재 소스에 적용 가능. E11 자료는 로컬 `experiment/`에 있고 Git 미추적이다.
- 발견: E11의 E08-A 내부 함수는 Quaternion 곱 산술을 공개 경로와 따로 적는다. 헌법 v1.1.0 V("내부 최적화를 위해 계약의 산술을 따로 구현하지 않는다")와 맞지 않을 수 있어 clarify에서 다룬다.
- 대기: FR-022 성능 수용 기준(추천: E11 관문 그대로 채택).
- 다음: 답을 spec에 반영 → 체크리스트 재확인 → clarify.

## 2026-12-18 · Claude Code · specify 답 반영, clarify 질문 대기
- 상태: specify 질문의 답(성능 수용 기준 = E11 관문 그대로)을 FR-022·SC-006에 반영했다. 품질 체크리스트 16/16. 미커밋.
- 대기: clarify Q1 — 물리 실행 내부 Pose 오차의 Quaternion 산술을 공개 경로와 공유할지(헌법 V) E11처럼 따로 둘지.

## 2026-12-18 · Claude Code · 실행 A clarify 멈춤
- 상태: clarify 질문 1건(Pose 오차 계산식 공유 → 공유)을 `## Clarifications`·FR-010·Assumptions에 반영했다. 더 물을 만한 큰 모호점은 없었다. 품질 체크리스트 16/16. 미커밋(마지막 커밋 `3dc47cc`).
- 결정: E08-A는 E11 통합 패치와 다른 코드가 되므로 E11의 E08-A 성능 수치를 근거로 쓰지 않는다(spec Assumptions).
- 다음: 커밋 승인 → 실행 B. plan에서 정할 것: 공유 계산식의 정의 위치와 E06·E08-A의 `transforms.py` 반영 순서, 기존 시험 재사용과 신규 동등성 시험 위치, 기능 결과 비교의 메타데이터 구분 방식, 비교 측정 절차·기록 위치(E11 근거의 공식 기록 범위 포함), Windows 추가 계측 범위.

## 2026-12-18 · Claude Code · 실행 B plan 끝
- 상태: plan, research(R1–R11), data-model, contracts 2개(internal-equivalence, perf-comparison), quickstart를 작성했다. Constitution Check 관문 8개 설계 전후 모두 PASS. 미커밋(마지막 커밋 `6a1aa57`).
- 결정: 착수 문서가 위임한 Windows 추가 계측은 하지 않는다(R9, 기존 `win_execution.py`가 승인 경로 7개를 headless와 비교). 개별 패치 E05·E06 해시가 manifest와 같고 현재 소스에 `--check -p2`로 적용됨을 확인했다.
- 다음: checklist → tasks → analyze.

## 2026-12-18 · Claude Code · 실행 B 끝(analyze, 멈춤)
- 상태: plan → checklist(`checklists/core-optimization.md` 37개, 모두 미검토) → tasks(T001–T034) → analyze를 마쳤다. 요구 32개(FR 23, SC 9) 모두 작업이 있다. 구현·시험 실행 없음. 미커밋(마지막 커밋 `6a1aa57`).
- 실패(analyze 지적 7건, 고치지 않음): H1 HIGH — SC-007 "CPU 시간이 늘지 않음·메모리가 지속적으로 늘지 않음"의 판정 기준(통계량·허용 폭·반복 수)이 없어 측정 노이즈로 판정이 흔들림. 사용자 결정 필요. M1 — US1–US3 Independent Test는 "이 변경만 반영"인데 tasks는 누적 반영(E05 → +E06 → +E08-A). M2 — T011 등이 `git archive`용 커밋을 요구해 승인 전 커밋이 생김. M3 — spec FR-022 "직접 최적화하지 않은 경로"와 계약의 "대표가 아닌 조건" 용어 불일치. L1 — T009 "base와 같은 CoreError" 표현이 헌법 III와 헷갈림(생성자 계약에서 기대값을 얻어야 함). L2 — pytest 세션 기록과 성능 요약이 같은 `records/core-optimization/`에 섞임. L3 — SC-001 "임의 skip 0"과 원본 저장소가 없을 때의 정당한 skip 구분 없음.
- 대기: (1) H1 기준 결정. 추천: 조건별 CPU(user+system) p50 증가율 ≤5%, RSS는 Warm 워커의 40번째 요청 뒤 RSS가 준비 직후 대비 +5% 이하. (2) M1–L3 처리 방식(추천: 전부 수정). (3) 실행 C 전 `checklists/core-optimization.md` 37개 검토.

## 2026-12-18 · Claude Code · analyze 지적 7건 반영
- 상태: 사용자 승인("추천안대로 반영")으로 H1·M1–M3·L1–L3을 spec·contracts·data-model·plan·research·tasks·quickstart에 반영했다. 남은 불일치 문구 없음. 미커밋(마지막 커밋 `6a1aa57`).
- 결정(사용자): CPU 관문은 11조건 각각 실행당 CPU(user+system) p50 증가율 ≤5%, 메모리 관문은 후보 Warm 워커의 40번째 요청 뒤 RSS가 준비 직후 대비 +5% 이하(spec FR-022, SC-007).
- 대기: 실행 C 전 `checklists/core-optimization.md` 37개 검토.
- 다음: 커밋 승인 → 체크리스트 검토 → 실행 C(T001).

## 2026-12-18 · Claude Code · 체크리스트 검토 끝
- 상태: `checklists/core-optimization.md` 37개를 검토해 모두 체크했다. 33개는 처음부터 충족, 4개(CHK015 대상 재확인 조건, CHK022 판정 우선순위, CHK034 측정 환경 동일성, CHK036 패치 파일 의존)는 contracts/perf-comparison.md, data-model §3.5, research R1을 보완한 뒤 충족. 미커밋(마지막 커밋 `0c5e047`).
- 다음: 커밋 승인 → 실행 C(T001).

## 2026-12-18 17:12 · Codex · 실행 C Phase 1
- 상태: 마지막 커밋 `17deeaf11`. 반영 전 기준 확인 및 Ubuntu·Windows 환경 확인 완료. 전체 시험 1,359개 수집, skip 0개를 기준으로 `validation/preflight.md`에 기록했다.
- 실패: 최초 전체 시험은 샌드박스 소켓 제한으로 실패 21·오류 71. 승인된 환경에서 전체 재실행은 통과 1,358·실패 1. E11의 기존 간헐적 실패 이력이 있는 `test_silent_connection_gives_way_to_another_app`의 BUSY 응답이 원인이며 동일 환경에서 개별 재확인 통과. 정확한 발생 원인은 미확인. 단일 전체 세션에서 전부 통과한 결과는 없음.
- 다음: 커밋 승인 → Phase 2(T004–T008) 비교 도구 구현과 base 대 base 확인. T020에서 기존 간헐적 실패 여부를 함께 확인한다.

## 2026-12-18 17:20 · Codex · 실행 C Phase 2
- 상태: 마지막 커밋 `a6bf03b7e`. base 대 base 진단·11조건 재생·Benchmark 비교 차이 0, 양쪽 Benchmark 36사례 MATCH 28 / MISMATCH 8. T004–T008 완료. 검증 근거는 validation/preflight.md에 기록했다.
- 실패: 첫 진단 배치는 긴 구간 검사로 중단하고 짧은 고정 seed 구간과 경계 진단을 포함하는 최종 도구로 재실행했다. Windows 전원 모드·AC 연결은 샌드박스에서 조회되지 않아 미측정이다.
- 다음: 커밋 승인 → Phase 3(T009–T011), E05 반영 전 구조 시험 실패 확인 후 패치 적용 및 충돌 동등성 검증.

## 2026-12-18 17:31 · Codex · 실행 C Phase 3
- 상태: 마지막 커밋 `160344434`. E05 단독 반영 및 충돌 동등성 관문 통과, 커밋 대기.
- 결정: spec US1의 독립 시험을 충족하기 위해 중간 진단 배치에서 재생 11조건도 대조했다. 전부 차이 0.
- 다음: 커밋 승인 → Phase 4(T012–T014), E06 회전 유효성 시험 추가 및 개별 패치 반영.

## 2026-12-18 17:45 · Codex · 실행 C Phase 4
- 상태: 마지막 커밋 `834043736`. E05+E06 동등성 관문 통과, 커밋 대기.
- 결정: 직교성 경계는 정확한 비대각 오차로, 행렬식 경계는 직교성 허용차 안에서 문턱 양쪽의 표현 가능한 값으로 확인했다.
- 실패: prepare의 최초 배치 ID가 pytest 기록 디렉터리와 충돌해 새 ID로 재실행했다. 진단 차이 0건.
- 다음: 커밋 승인 → Phase 5(T015–T019), E08-A 공유 Pose 오차 계산식 반영 및 동등성 검증.

## 2026-12-18 17:51 · Codex · 실행 C Phase 5
- 상태: 마지막 커밋 `b6287658a`. E05+E06+E08-A 동등성 관문 통과, 커밋 대기.
- 결정: Quaternion norm 허용차 경계는 문턱 양옆의 표현 가능한 float64 값으로 확인했다. 승인 Free 경로의 물리 step별 오차와 기록을 대조했다.
- 실패: 신규 통합 시험의 초기 설정에 시간표가 빠져 실패했다. 기존 승인 시간표 규칙을 전달해 전체 관련 시험을 재실행했고 150개 모두 통과했다. 기준 대비 진단·재생 11조건 차이 0건.
- 다음: 커밋 승인 → Phase 6(T020–T023), 전체 Ubuntu 회귀 및 승인 커밋 기반 기능·Benchmark·Windows 검증.

## 2026-12-18 18:19 · Codex · 실행 C Phase 6
- 상태: 마지막 커밋 `dacc22eeb`. 전체 Ubuntu 1,435개 및 실제 Windows 23개 통과, 기능·Benchmark 비교 차이 0, 공개 계약 동일. 통합 회귀 관문 통과, 커밋 대기.
- 결정: T020의 전체 tests diff에는 Phase 2 비교 도구 5개가 포함되므로, pytest 파일 변경 범위는 Phase 2 종료 커밋도 기준으로 확인했다. 기존 시험 수정 없이 신규 76개가 추가되었다.
- 다음: 커밋 승인 → Phase 7(T024–T031), 성능 측정 도구와 pilot 및 공식 배치 검증.

## 2026-12-18 18:43 · Claude Code · 실행 C Phase 7 (T024–T028)
- 상태: 마지막 커밋 `66a55a6f3`. 측정 도구(worker·bench·summarize)와 집계 시험 미커밋. pilot `phase7-pilot-b-20261218` 11조건 기능 일치, W-P-CYL +25.9%로 R3 위험 없음.
- 결정: Warm 워커는 조건마다 비교군별로 새로 띄움(rss_after_prep·rss_after_40을 조건별로 정하기 위해). pilot·본·재확인은 배치를 각각 새로 만듦(tasks 기준, quickstart §6은 T034에서 맞춤).
- 실패: 첫 pilot 배치 `phase7-pilot-20261218`은 PowerShell cp949 출력 디코딩 오류로 측정 전 중단. `common.py`가 cp949도 읽도록 고침.
- 다음: T029 본 배치(약 20분) → T030 독립 재확인 → T031 판단.

## 2026-12-18 19:05 · Claude Code · 실행 C Phase 7 (T029)
- 상태: 본 배치 `phase7-main-20261218` 게시. p50·p95·CPU·기능 관문 통과, 메모리 관문 미달(후보 Warm 워커 4개 조건 +13–27%). base 워커도 +11–23%로 비슷하고 RSS는 약 37 MB 계단으로 오르내림. 도구·문서 미커밋.
- 대기: 메모리 관문 처리. 추천 B(측정 규칙을 정하는 사용자 결정 후 T030부터). A 정의 그대로 T030 진행, B 규칙 보완(spec·contract 갱신) 후 새 배치, C 원인 진단(tracemalloc·malloc_trim) 먼저.
- 다음: 답에 따라 T030. 정의 그대로면 두 배치 모두 미달 시 data-model §3.5에 따라 FAIL.

## 2026-12-18 19:10 · Claude Code · 실행 C Phase 7 (메모리 관문 답)
- 결정: 사용자 답 B. Warm 조건마다 측정 요청 1–10번째 RSS p50(early)·31–40번째 p50(late)으로 (1) 후보 증가율 ≤ base 증가율 + 5%p, (2) 후보 late ≤ base late × 1.05, 배치마다 판정. 워커 종료 직전 malloc_trim(0) 뒤 RSS는 진단만. `phase7-main-20261218`은 옛 기준 미달 기록으로 남김.
- 다음: spec FR-022·SC-007·contract 갱신, 도구 반영 → 새 본 배치 → T030.

## 2026-12-18 21:30 · Claude Code · 실행 C Phase 7 (T029 재측정·T030)
- 상태: 마지막 커밋 `4cf0ff717`. 메모리 기준 갱신(spec·contract·도구·시험 21개 통과)과 새 배치 `phase7-main-b-20261218`·`phase7-recheck-20261218` 게시는 미커밋. 두 배치 모두 p50·p95·CPU·기능 관문은 통과했고, 메모리 관문은 갱신 기준으로도 미달.
- 결정: 미달 조건이 배치마다 바뀌고, malloc_trim(0) 뒤 RSS는 두 비교군 모두 127–140 MB로 돌아옴(진단).
- 대기: 메모리 미달 처리. A 그대로 FAIL 확정, B 기준 재정의 후 새 배치, C 판정과 무관한 누수 진단(요청 수백 회, 일정 간격으로 trim 뒤 RSS 추이) 후 결정. 추천 C. T031 대상 재확인(W-K-FREE·W-P-FREE·W-K-CYL·W-P-CYL)도 이 답에 따라 진행.
- 다음: 답에 따라 T031 → Phase 7 커밋 제안.

## 2026-12-18 21:52 · Claude Code · 실행 C Phase 7 (T035 준비)
- 상태: 마지막 커밋 `7a2853f34`. 메모리 기준 재확정(spec·contract·data-model·tasks T035·quickstart), `memory.py`, 지연 배치 메모리 진단화, 시험 22개 통과는 미커밋.
- 결정: 사용자 답 C + 메모리 관문 재확정(trim_rss(300)−trim_rss(50) ≤ base + 5 MB, trim_rss(300) ≤ base × 1.05, 미달 시 FAIL). MB = 1,024 KiB. 메모리 배치 요청은 지연 배치처럼 base·후보 교대.
- 대기: 짧은 시험 `phase7-memory-probe-20261218`(7조건 × 25회, 387초, 판정 아님)로 본 메모리 배치 약 60분 추정. 측정 시작 승인.
- 다음: 메모리 배치 → T031(메모리 판정 없음) → Phase 7 커밋 제안.

## 2026-12-18 22:56 · Claude Code · 실행 C Phase 7 끝 (T035·T031)
- 상태: 마지막 커밋 `bf3f6efa5`. 메모리 배치 `phase7-memory-20261218` 미달(W-K-BOX (2), W-K-EDGE (1)). 사용자 결정에 따라 FAIL 확정. T031 대상 재확인 4조건 통과. 결과 기록과 게시 요약 미커밋.
- 다음: 커밋 승인 → Phase 8(T032 완료 보고 최종 판정 FAIL, T033, T034). quickstart §6은 배치 분리·memory.py에 맞춤.

## 2026-12-18 23:26 · Claude Code · 실행 C Phase 8 끝 (T032–T034)
- 상태: 마지막 커밋 `974aa3302`. 완료 보고(최종 판정 `FAIL`, 메모리 관문 미달), T033 계약 일치 확인, quickstart 실행·수정, Phase 8 pytest 기록 미커밋. tasks 34+1개 모두 체크.
- 결정: 착수 전 확인에서 spec.md(21:52)가 plan.md(16:54)보다 새로웠으나, plan은 메모리 기준을 spec FR-022 ID로만 참조하고 바뀐 것은 Phase 7 사용자 결정의 메모리 기준뿐이라 plan 재실행 없이 진행. Phase 8에서는 본·재확인·메모리 배치를 다시 측정하지 않음(Core가 `dacc22eeb` 뒤 바뀌지 않음), quickstart §6은 pilot 배치로 명령만 확인.
- 실패: quickstart §6 원안대로 같은 배치에서 pilot 뒤 main을 실행하면 `bench.py`가 거부(종료 2). 문서를 배치 분리로 고침.
- 대기: FAIL 이후 방향(메모리 원인 진단·변경 조정·기준 재설정·미반영)은 사용자 결정. converge는 판정이 FAIL이라 바로 권하지 않음.
- 다음: 커밋 승인 → docflow Update 안내(requirements §미결정, roadmap 4단계 상태, E11 링크).

## 2026-12-19 · Claude Code · 메모리 미달 원인 진단 (T036)
- 상태: 사용자 결정("1단계 진단부터")으로 `tests/perf/memdiag.py`를 만들어 배치 `memdiag-20261219`를 실행했다. 결과는 `validation/memory-diagnosis.md`, 게시 요약은 `baseline/core-optimization/memdiag-20261219/`. 판정에 쓰지 않으며 최종 판정 `FAIL`은 그대로다. 미커밋(마지막 커밋 `1af5916ee`).
- 결과: `mallinfo2` 사용 중 바이트가 모든 워커에서 base·후보 같음(67.4–67.5 MB). gc 객체 차이는 고정 +7개(함수 8개). trim 뒤 RSS는 같은 비교군 워커끼리도 최대 8.0 MB(base끼리 6.2 MB) 차이. CPython 블록 증가는 후보가 평균 약 55개 많음(KB 단위). 미달은 워커 1개 측정의 워커 간 차이로 설명된다.
- 대기: 다음 방향(새 기준을 측정 전에 확정하고 재판정 / 위험 수용 / 현 판정 유지) 사용자 결정.

## 2026-12-19 · Claude Code · 메모리 재판정 (T037)
- 상태: 사용자 승인으로 새 메모리 기준(사용 중 메모리 `mallinfo2`, 워커 3개 중앙값, 허용 폭 유지)을 spec·계약·data-model·tasks에 적고 도구와 함께 측정 전에 커밋(`ea43fbabc`). `phase7-memory-rejudge-20261219`에서 Warm 7조건 모두 통과. 완료 보고 최종 판정을 `PASS`로 갱신. 결과 기록 미커밋.
- 다음: 커밋 승인 → 004 브랜치 반영 여부(사용자 결정)와 docflow Update 안내.

## 2026-12-19 · Claude Code · docflow Update (4단계 완료 반영)
- 상태: 사용자 승인으로 docflow Update 실행. requirements §미결정(4단계 기준 확정, 완료 보고 §4.3 링크), roadmap 4단계 `완료`와 E11 링크를 4단계 research로 교체(원본은 로컬 전용 명시), architecture 저장소 구성(`records/core-optimization/`, `experiment/` Git 미추적). `validate_documents.py --check-ids` PASS. 미커밋.
- 다음: 커밋 승인 → main 병합 방식(이전 기능은 GitHub PR) 사용자 결정.

## 2026-12-19 · Claude Code · 최종 점검과 문서 정리
- 상태: 최종 점검에서 전체 Ubuntu 시험 1,461개 통과, task 37개 체크, 세 최적화가 계약대로 적용됨을 확인. T037을 반영하지 못한 문서 4곳(quickstart §6, performance.md 판정 정리, plan 구조, tests/perf/README)을 고침. 미커밋.
- 다음: 커밋 승인 → PR #5에 push.

## 2027-01-01 04:25 · Claude Code · 공식 Benchmark 재측정
- 상태: 사용자 결정으로 4단계 성능을 공식 Benchmark로 다시 측정했다. 기준은 측정 전에 [official-benchmark.md](validation/official-benchmark.md) §1–§3에 확정했다. 최종 판정 `PASS`. 미커밋(마지막 커밋 `402faff00`).
- 결과: 진단·재생 13조건·공식 사례 29개 차이 0. 대표 p50 개선 W-K-CYL 48.6%/49.2%, W-P-CYL 26.1%/27.5%(본/재확인). 추가한 W-K-CLUT 63.2%/63.9%. 메모리 Warm 9조건 통과.
- 도구: `prepare.py --base-core-from`, 장애물 많은 조건 2개 추가. `compare.py --benchmark`가 상위 폴더 없이 멈추던 문제를 고침.
- 대기: 이전(E01 입력) 4단계 측정 자료의 삭제 범위는 사용자 확인 필요.
- 다음: 커밋 승인 → 이전 자료 정리 → main 병합 결정.

## 2027-01-01 14:07 · Claude Code · 이전 4단계 자료 삭제
- 상태: 공식 Benchmark 재측정을 `cdc9df561`로 커밋한 뒤, 사용자 승인으로 이전 자료를 지웠다. 미커밋.
- 지운 것: `experiment/core-optimization/` 전체, `runs/perf/`의 이전 배치 22개, `runs/service/`의 2026-12-17~18 기록 103개, `runs/windows/`의 2026-12-18 기록 2개, `baseline/core-optimization/`의 이전 요약 7개, `tests/perf/memory.py`.
- 남긴 것: 사전 실험의 결론([preliminary-experiments.md](validation/preliminary-experiments.md)), 이 폴더의 문서, `records/core-optimization/pytest/`, `official-*` 측정 자료. 저장소 밖 E01 원본은 삭제 전후가 같음을 확인했다.
- 다음: 커밋 승인 → main 병합 결정.

## 2027-01-01 14:44 · Claude Code · 결과 요약 폴더 이름 변경
- 상태: 사용자 승인으로 `baseline/`을 `records/`로 바꿨다. 이후 만들 Classical Baseline과 이름이 겹치지 않게 하기 위해서다. 전 단계 문서와 `tests/perf/summarize.py`의 경로를 함께 고쳤다. 미커밋.
- 예외: 삭제한 이전 요약(`phase7-*`, `memdiag-*`)을 가리키는 옛 경로는 그대로 뒀다. 그 파일은 Git 이력의 `baseline/` 아래에만 있다.

## 2027-01-01 15:01 · Claude Code · 문서 모순 정리
- 상태: 이전 자료 삭제와 재측정 뒤 설명이 어긋난 문서에 안내를 더했다(4단계 quickstart·spec·research·perf-comparison·preflight, 5단계 spec·tasks·완료 보고, `tests/perf/README.md`). 과거 수치, 판정, 기준은 바꾸지 않았다.
- 남김: Classical Baseline 범위(`docs/project-overview.md`)와 헌법 IX의 제작 순서 참조는 다음 단계의 docflow·헌법 갱신에서 다룬다.
