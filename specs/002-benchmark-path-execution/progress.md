# Progress — 002-benchmark-path-execution

## 2026-12-14 18:25 · Claude Code · 실행 A specify 질문 대기
- 상태: 브랜치 `002-benchmark-path-execution`을 `docs/stage1-complete`(`e562de9`, PR #2 미병합)에서 만들었다. spec 초안과 품질 체크리스트가 미커밋이다. 활성 기능은 `.specify/feature.json`(git 무시 대상)으로 002로 전환했다. 착수 조건(1단계 완료, 공유 계약 두 건 확정)은 `docs/roadmap.md`·`docs/architecture.md`로 확인했다.
- 결정: Benchmark 원본은 `results.md`의 머리말과 ‘U7 발행·로더’ 절만 읽었다. manifest와 `private/` 폴더는 열지 않았다(접근 범위 확인 전).
- 대기: specify의 [NEEDS CLARIFICATION] 3건. Q1 사용할 사례 범위(추천: DEV 20 + 기능 16), Q2 검증용 경로 확보 방식(추천: 유효로 재검증된 시작–목표 직접 구간 + 사람이 작성해 재검증한 경로), Q3 물리 실행 합격 기준(추천: 완료 + 금지 접촉 없음 + 최종 목표 도달 오차 임계값).
- 다음: 답을 spec에 반영 → 체크리스트 재확인 → clarify.

## 2026-12-14 18:31 · Claude Code · 실행 A clarify 멈춤
- 상태: specify 질문 3건과 clarify 질문 4건의 답을 spec에 반영했다(specify 답은 FR-007·FR-012·FR-019, clarify 답은 `## Clarifications`). 품질 체크리스트 16/16. 미커밋(마지막 커밋 `e562de9`).
- 결정: 직접 구간을 정상 재생 경로로 쓸 때의 "유효" 기대값이 검증 대상 코드에만 기대지 않도록, 경로마다 독립 근거를 기록하는 가정을 spec Assumptions에 추가했다(헌법 III). 근거의 종류는 plan에서 정한다.
- 다음: 커밋 승인 → 실행 B. plan에서 정할 것: 시간표 규칙·보간·표본 정책, 최종 도달 허용차·마무리 구간·반복 수, 사례 ID 매핑과 manifest, 수작업 경로 형식과 승인 기록, 직접 구간 유효의 독립 근거, 재생 결과 계약의 정의 위치.

## 2026-12-14 18:44 · Claude Code · 실행 B analyze 멈춤
- 상태: plan, research(R1–R15), data-model, contracts 4개(replay-api, path-format, replay-config-and-records, benchmark-trace), quickstart, checklists/replay-benchmark.md(34개, 미검토), tasks.md(T001–T052)를 작성했다. 미커밋(마지막 커밋 `baa5c0c`). Constitution Check 7개 관문 설계 전후 모두 PASS.
- 결정: 재생 계약 정본은 data-model.md + `core/motionlab_core/contracts.py`. Benchmark 코드는 `benchmark/motionlab_benchmark/`(core에만 의존). CLI는 `python -m motionlab_core.replay_run`. 시간표는 `constant_joint_speed`, 참조는 관절 선형 보간, 물리 참조는 매 step 갱신.
- 대기: (1) research R13 정량 값 승인(T004 멈춤 지점; 제안 0.03 rad, 2.0 s, 0.5 rad/s, 0.1 s, 기록 간격 10, 반복 수). (2) analyze HIGH C1: 승인된 수작업 정상 경로의 기구학 `VALID` 기대값이 Core 재검증 결과에 기대어 헌법 III과 가깝다 — 승인 자료에 독립 근거를 넣을지, 그 시험을 회귀 확인으로 명시할지 결정 필요. (3) analyze MEDIUM 4건(I1 원본 누락·해시 불일치 처리, I2 timeseries.csv TCP Pose 열 누락, U1 `benchmark_trace_ref` 출처, G1 첫 waypoint 무효 기구학 시험 누락).
- 다음: 지적 처리 방식 결정 → (고치면 plan 또는 tasks 재실행) → checklist 검토 → 커밋 승인 → 실행 C.

## 2026-12-14 18:48 · Claude Code · 실행 B analyze 지적 반영
- 상태: 사용자 지시("추천안대로 수정")로 analyze 지적 8건을 research·data-model·contracts·plan·tasks에 반영했다. 미커밋(마지막 커밋 `baa5c0c`). 다시 확인했을 때 CRITICAL·HIGH는 없다.
- 결정: C1 — 정상 경로 승인 자료에 Core 판정과 따로 확인할 근거(장애물 목록, waypoint TCP 위치, 최소 거리·형상쌍)와 최소 여유 기준 `min_clearance_m`(제안 0.02 m, R13)을 넣는다. 승인 경로의 기구학 `VALID` 시험은 일관성·회귀 확인으로 명시했다. I1 — manifest 누락·불일치는 전체 오류, 개별 원본 누락·불일치는 그 사례만 `EXCLUDED`. I2 — `timeseries.csv`에 참조·실제 TCP Pose 열을 추가했다. U1 — 경로 출처에 `trace_ref`(`<파일>#<case_id>`)를 추가했고, Core는 이 값을 옮겨 적기만 한다. I3 — "중단" 판정의 대응표를 data-model에 추가했다. G1·G2·I4 — tasks T025/T026/T031/T040과 Phase 2 안내를 보강했다.
- 대기: research R13 정량 값 승인(T004, `min_clearance_m` 포함). checklist `replay-benchmark.md` 검토.
- 다음: 커밋 승인 → 실행 C.

## 2026-12-14 18:51 · Claude Code · checklist 검토
- 상태: `checklists/replay-benchmark.md`의 34개 항목을 설계 문서와 대조했다. 30개 충족(`[x]`), 4개 미충족(CHK003·CHK004·CHK005·CHK016, 항목 아래에 사유를 적음). 미커밋(마지막 커밋 `058f225`).
- 대기: 미충족 4건의 보완 여부 — CHK003은 비교 상태 `INCOMPLETE` 조건과 형상 미지원 제외 사유, CHK004는 사례 종류별 용도 규칙, CHK005는 `user_provided` 근거, CHK016은 장애물 배치 비교 기준. research R13 정량 값 승인(T004)도 남아 있다.
- 다음: 보완 → 해당 항목 재검토 → 커밋 → 실행 C.

## 2026-12-14 18:53 · Claude Code · checklist 미충족 보완
- 상태: 사용자 지시("보완해줘")로 미충족 4건을 보완하고 다시 검토했다. checklist 34/34 충족. 미커밋(마지막 커밋 `058f225`).
- 결정: CHK003 — research R3에 비교 상태 순서 표(`EXCLUDED` → `INCOMPLETE` → `MISMATCH` → `MATCH`)를 추가하고, R2에 `UNSUPPORTED_SHAPE`, 사유 코드 `CORE_CHECK_INCOMPLETE`를 추가했다. CHK004 — data-model에 사례 종류별 `uses` 표를 추가했다. CHK005 — research R5에 `user_provided` 행을 추가했다(시험 기대값으로 쓰지 않음). CHK016 — research R5에 장애물 배치 비교 기준을 정의했다(`(shape, size, position, orientation)` 정렬 목록, `w ≥ 0` 부호 맞춤, 빈 장면은 한 배치). tasks T015·T016·T047도 맞췄다.
- 대기: research R13 정량 값 승인(T004).
- 다음: 커밋 승인 → 실행 C.

## 2026-12-14 18:55 · Claude Code · R13 정량 값 승인 기록
- 상태: 사용자가 research R13 제안 값을 수정 없이 승인했다. research R13을 확정으로 바꾸고 plan·contracts(replay-api, replay-config-and-records)의 표기를 맞췄으며 tasks T004를 완료로 표시했다. 실행 C는 사용자 지시("아직 실행은 하지마")로 시작하지 않았다. 미커밋(마지막 커밋 `2af2242`).
- 결정: 확정 값 — 최종 도달 허용차 0.03 rad, 마무리 구간 2.0 s, 기본 관절 속도 0.5 rad/s, 구간 최소 시간 0.1 s, 기록 간격 10 step, 정상 경로 최소 여유 0.02 m, 반복 수 사례당 1회(결정성·일시정지 비교 시험은 2회, 완전 일치).
- 대기: 없음.
- 다음: 커밋 승인 → 실행 C(첫 작업 T001부터, `configs/validation/tolerances.yaml` 반영은 T005).

## 2026-12-14 19:02 · Claude Code · 실행 C Phase 1 (Setup)
- 상태: T001–T003을 구현했다. 새 시험 3개와 전체 698개가 통과했다. 미커밋(마지막 커밋 `e13b39e`).
- 결정: git이 빈 폴더를 추적하지 않아 T002의 빈 폴더 6개에 `.gitkeep`을 두었다(실제 파일이 생기면 지워도 된다). T003은 주석·docstring에 걸리지 않도록 문자열 검색 대신 `ast`로 import 문만 검사하고, T001 경로 설정도 확인하도록 `motionlab_benchmark` import 위치 시험을 더했다.
- 다음: 커밋 승인 → 실행 C Phase 2(T005부터, T004는 완료).

## 2026-12-14 19:14 · Claude Code · 실행 C Phase 2 (Foundational)
- 상태: T005–T012를 구현했다. 전체 시험 784개가 통과했다(이전 698개 + 새 시험 86개). 미커밋(마지막 커밋 `0e81bdf`).
- 결정:
  - T005: `tolerances.yaml`에 `replay:` 절이 생겨 `config.py`의 `load_tolerances`도 이 묶음을 받게 했다(필드 `replay_*`). 기존 값은 바꾸지 않았다.
  - T007: data-model에 없는 보조 타입을 더했다 — `TimetableSource`, `Acceptance`·`AcceptanceReason`, `SegmentSummary`, `KinematicFirstInvalid`, `TrackingSummary`.
  - T007: `JointPath`에 `scene_path`(경로 파일 기준으로 푼 장면 절대 경로)를 더했다. replay-config 계약의 "장면은 경로 파일의 scene을 쓴다"를 실행 쪽에서 쓰기 위해서다.
  - T007: 결과의 중단 정보는 `stop_reason`·`stop_message`·`error_code` 세 필드로 나눴다.
  - T007: 재생 타입을 `test_field_units.py`의 등록 대상 목록에도 더했다.
  - T011: `validate_path`의 관절 한계는 원본 모델 한계(`load_robot_model().joint_ranges`, 캐시)에서 읽는다. `reference_at`은 음수·비유한 시간을 `INVALID_INPUT`으로 거절하고, waypoint 시간에서는 waypoint 값을 그대로 돌려준다.
- 다음: 커밋 승인 → 실행 C Phase 3(US1, T013부터).

## 2026-12-14 19:33 · Claude Code · 실행 C Phase 3 (US1)
- 상태: T013–T024를 구현했다. 실제 원본으로 변환·재검증했고 결과는 MATCH 28, MISMATCH 8, EXCLUDED 0, INCOMPLETE 0이다(RunId `20261214T103044Z-858d8f`). 원본 25개 파일의 SHA-256은 실행 전후로 같다. 전체 시험 851개가 통과했고 skip은 0개다(원본이 있어 T018도 실행됨). 미커밋(마지막 커밋 `899a1b1`).
- 결정: `revalidation.csv`에 `source_dataset`·`source_sha256` 열을 더했다(spec SC-002, contracts·data-model 반영). 비교 사유 코드 5개를 추가했다(`ENDPOINT_INPUT_REJECTED`, `DIRECT_NOT_INVALID`, `CATEGORY_DIFFERS`, `EXPECTED_INPUT_ERROR_DIFFERS`, `ENDPOINT_VALID_UNDER_CORE`). `cases.yaml`은 결정적 출력을 위해 판독 시각(`read_at_utc`)을 쓰지 않는다. 대신 실행 시각은 재검증 기록 `<RunId>/summary.csv`에 남긴다. 원본 SHA 전후 비교는 변환 때 `cases.yaml`의 `source_integrity`에 기록하고, 재검증 보고서는 이를 옮겨 적은 뒤 다시 확인한다. 금지 키가 검출되면 사례 단위가 아니라 전체 오류로 처리한다. 로봇 형상은 원본과 Core를 완전 일치로 비교했고 모두 같았다. INVALID-START/GOAL의 bounds·collision 구분은 `case_id` 접미사로 한다.
- 대기: T023 불일치 8건 보고(DEV 끝점 5건 `ENDPOINT_INVALID_UNDER_CORE_MARGIN`, NEAR-CONTACT 3건 `POLICY_THRESHOLD_DIFFERS`). Core 기준은 바꾸지 않았고 다음 작업을 막지 않는다. 정상 재생 후보는 FREE 4건뿐이다. R5대로 OBS 장면에는 수작업 경로가 필요하다(Phase 8).
- 다음: 커밋 승인 → 실행 C Phase 4(US2, T025부터).

## 2026-12-14 19:56 · Claude Code · 실행 C Phase 4 (US2)
- 상태: T025–T029를 구현했다. 새 시험 26개를 포함해 전체 877개가 통과했다. 미커밋(마지막 커밋 `0aa2d76`).
- 결정: 길이 0인 구간은 001 `collision-policy/1` §길이 0대로 `n = 0`(표본 1개)로 둔다. 그래서 시간 있는 경로의 정지 구간은 앞 표본을 공유하고 새 표본이 없다. `s = 1` 표본은 보간식 대신 waypoint 값을 그대로 쓴다(`reference_at`과 같은 규칙, 부동소수 오차로 공유 끝점이 waypoint와 달라지지 않게). 공유 표본은 두 구간 판정에 모두 들어가고 표본 기록의 `segment`는 앞 구간(`s = 1`)이다. 앞 구간이 표본 한도로 건너뛰어지면 다음 구간의 시작 표본을 따로 검사한다.
- 결정: `new_execution`은 `timetable_rule`이 없으면 기본값을 넣지 않고 계약대로 `INVALID_CONFIG`를 낸다. PHYSICS는 Phase 5(T032)까지 `NotImplementedError`다. 예외가 난 tick은 실행을 `STOPPED(ERROR)`로 끝낸 뒤 예외를 다시 올린다(실행이 남아 시뮬레이션을 막지 않게, T035 범위의 일부를 미리 넣음). `start/pause/resume/stop/wait`와 `reset()`·`close()`의 실행 종료 처리는 Phase 6(T035·T036)에 남겼다.
- 다음: 커밋 승인 → 실행 C Phase 5(US3, T030부터).

## 2026-12-14 21:00 · Codex · 실행 C Phase 5 (US3)
- 상태: 마지막 커밋은 `d483602`이며 Phase 5 변경은 미커밋이다. 전체 885개 시험 통과, skip 0개. 실제 MuJoCo 수치 경고를 주입한 별도 확인에서도 첫 step에서 `STOPPED(NUMERICAL_ERROR)`로 끝났다.
- 결정: `physics` 생략 시 승인된 프로젝트 설정을 사용한다. 수치 오류의 최종 오차는 마지막 유한 표본(없으면 시작 자세) 기준으로 남긴다. T031의 CSV 계약은 결과 객체의 참조·실제 TCP Pose로 대조했고, CSV 생성은 Phase 7이다.
- 다음: 커밋 승인 후 실행 C Phase 6(T033부터). Phase 7 설정 로더 착수 시 YAML 계약의 `settle_s ≥ 0`과 현재 `PhysicsSettings`의 0 거부를 맞춰야 한다.

## 2026-12-14 21:11 · Codex · 실행 C Phase 6 (US4)
- 상태: Ubuntu headless 전체 911개 통과, skip 0개. 마지막 커밋은 `45d2e8b`이며 Phase 6 변경은 미커밋이다. 시험 기록은 `runs/phase-6-tests/20261214T121024Z-49eb1d/summary.csv`에 있다.
- 결정: `wait()`는 일시정지·종료·타임아웃에서 현재 상태를 반환한다. `on_tick`의 일시정지와 사용자 중단 요청은 tick 경계에 적용한다. 실행 스레드를 기다려야 하는 reset·close는 tick 외부에서 호출한다. 시작 전 물리 실행을 중단하면 실행 생성 시점의 관절 상태와 시간을 사용한다.
- 다음: 커밋 승인 후 실행 C Phase 7(T037부터).

## 2026-12-14 21:25 · Codex · 실행 C Phase 7 (US5)
- 상태: Ubuntu headless 전체 944개 통과, skip 0개. 마지막 커밋은 `07b0d24`이며 Phase 7 변경은 미커밋이다. 시험 기록은 `runs/phase-7-tests/20261214T122353Z-115f25/summary.csv`에 있다.
- 결정: 설정·경로 사본과 해시는 실행에 사용한 바이트를 기준으로 기록한다. 두 CLI 예제는 저장소 밖 작업 폴더에서도 종료 코드 0이며, 기본 장면의 시험용 경로라 물리 예제의 합격 판정은 `NOT_EVALUATED`다.
- 다음: 커밋 승인 후 실행 C Phase 8(T044부터).

## 2026-12-14 21:31 · Codex · 실행 C Phase 8 착수 중단
- 상태: 마지막 커밋은 `9811ab1`이다. Phase 8의 첫 후보를 로드하는 단계에서 중단했다.
- 실패: T044의 승인 전 경로가 `INVALID_PATH`(`provenance.approval`)로 거부됐다. 데이터 모델과 Core는 `basis: user_approval`에 승인 기록을 요구한다. 관련 단위 시험 2개가 통과해 기존 동작을 확인했다.
- 대기: Benchmark 정상 후보는 승인 없이 기구학 재검증할 수 있게 계약을 조정하고, 물리 합격 시험은 승인된 경로로 제한하는 방안의 사용자 결정.
- 다음: 기능 설계 조정 승인 후 경로 계약·검증과 시험을 맞추고 T044부터 재개한다.

## 2026-12-14 21:34 · Codex · 실행 C Phase 8 최소 여유 기준에서 중단
- 상태: 사용자가 Phase 8 진행을 포괄 승인해 후보 경로 계약 수정과 T044를 진행했다. 관련 headless 시험 113개가 통과했다. 마지막 커밋은 `9811ab1`이다.
- 실패: [재검증 기록](phase-8-revalidation.md)의 FREE 4건은 모두 `VALID`지만 바닥과 `shoulder_link/0` 사이 3 mm 고정 거리로 승인 기준 20 mm를 충족하지 못했다. 장애물 후보 3곳의 원본 끝점도 같은 형상 쌍에서 3 mm였다. 경유점 변경으로 이 상한을 넘을 수 없다.
- 대기: 기존 정량 기준의 새 적용 범위를 확정해야 한다. 추천안은 승인 후보의 20 mm를 외부 장애물 쌍에 적용하고, 전체 최소 거리를 그대로 기록하며 전체 충돌 판정에는 기존 Core 정책을 적용하는 것이다.
- 다음: 기준 확정 후 T045–T047을 재개한다. 현재 기준을 충족한 승인 후보는 없다.

## 2026-12-14 21:46 · Codex · 실행 C Phase 8 T046 승인 대기
- 결정: 2026-12-14 사용자 승인으로 `0.02 m` 기준에서 `floor / shoulder_link/0`, `pose_base_proxy / upper_arm_link/0` 두 쌍만 제외했다. Core 정책으로 두 쌍을 계속 판정한다. 승인 YAML은 기준 거리만 보관하고 전체 최소 거리는 승인 자료에 기록한다.
- 상태: [승인 자료](phase-8-revalidation.md)의 FREE 4건, BOX·CYL 수작업 경로 2건이 기준을 충족한다. MULTI는 원본 목표 자세의 자기 형상 쌍 거리 19.786379 mm로 제외했다.
- 검증: 첫 headless 전체 시험은 기대 충돌 시험이 FREE 파일까지 선택해 949개 통과, 1개 실패, skip 0개였다. `purpose`로 경로를 선별하도록 수정한 뒤 전체 953개 통과, 실패 0개, skip 0개를 확인했다.
- 대기: 6개 후보의 정상 재생 합격 시험 사용 승인. 사용자의 이번 지시에 따라 T046에서 멈추고, 아직 경로 승인 기록을 쓰거나 T047을 실행하지 않았다.

## 2026-12-14 21:56 · Codex · 실행 C Phase 8 T047 재개
- 결정: 2026-12-14 사용자가 T047 진행을 승인했다. 제시된 FREE 4건과 BOX·CYL 경로에 한해 T047 기구학·물리 합격 시험 사용 승인을 기록했다.
- 상태: 마지막 커밋은 `9811ab1`이다. T047 headless 시험 8개 통과, 실패 0개, skip 0개. 승인된 6개 경로 모두 기구학 `VALID`, 물리 `PASS`, 금지 접촉 0건이다. 최대 최종 관절 오차는 `0.016715809 rad`였다.
- 다음: [경로별 검증과 시험 기록](phase-8-revalidation.md#t047-두-모드-통합-시험)을 확인하고 Phase 8 커밋을 승인받는다. 이후 Phase 9(T048부터).

## 2026-12-15 15:30 · Codex · 실행 C Phase 9

- Ubuntu headless에서 `000c610` 기준으로 전체 시험과 기준선 실행 모두 961개 통과, 실패·skip 0개를 확인했다. Phase 9 변경은 미커밋이다. [기준선 CSV](../../baseline/benchmark-path-execution/20261215T062815Z-75a464/summary.csv)
- Benchmark를 임시 폴더 두 곳에서 재현했다. 각 실행의 36개 결과는 커밋된 기록과 같았고(MATCH 28, MISMATCH 8), 원본 25개 파일의 SHA-256은 전후에 같았다. Menagerie 27개 파일은 manifest와 일치했고 원본 보존 시험 5개가 통과했다.
- Phase 9 변경의 커밋 승인과 `converge`가 다음 단계다. [docflow 반영 항목](plan.md#docflow-반영-안내-구현-전에는-고치지-않음)

## 2026-12-15 15:36 · Codex · converge

- `825aa78`의 구현을 기능 요구사항 31개, 성공 기준 13개, 인수 시나리오 29개, 기존 작업 52개와 헌법 I–VII에 대조했다. Ubuntu headless 전체 시험은 961개 통과, 실패·skip 0개였다.
- 합성 원본에서 `SCREEN` 선택 시 분할 외 사례를 읽는 동작과 `q_start` 누락 시 재검증이 `AttributeError`로 중단되는 동작을 재현했다. 후속 작업 2개를 추가했다.
- 다음 실행은 Phase 10의 T053–T054를 구현하고 `converge`를 다시 하는 순서다.

## 2026-12-15 15:43 · Codex · 실행 C Phase 10

- Ubuntu headless 전체 시험 968개가 통과했고 실패·skip은 0개였다. 마지막 누락 검사 보완 후 Benchmark 관련 시험 74개를 다시 실행해 모두 통과했다. 변경은 `825aa78` 위에 미커밋 상태다.
- 실제 원본으로 다시 변환·재검증한 36개 사례의 출력은 실행 ID를 제외하고 기존 기록과 일치했고 원본 25개 파일의 SHA-256도 같았다.
- 다음은 변경 범위와 시험 결과 확인, 커밋 승인, `converge` 재실행 순서다.

## 2026-12-15 15:48 · Codex · converge 재실행

- Phase 10을 `ae013cc`에 커밋했다. 전체 headless 시험은 968개 통과, 실패·skip 0개였다. 실제 Benchmark 36개 결과를 재현했고 원본 25개 파일 SHA-256이 일치했다.
- 합성 입력에서 길이 2의 상자 크기는 재검증을 `INVALID_SCENE`으로, 숫자로 변환할 수 없는 관절값은 변환을 `ValueError`로 중단했다. 사례별 형식 오류 처리 작업 T055를 추가했다.
- 다음은 `실행 C: phase 11` 뒤 `converge` 재실행이다.

## 2026-12-15 15:55 · Codex · 실행 C Phase 11

- Ubuntu headless 전체 시험 971개가 통과했고 실패·skip은 0개였다. 승인 원본의 변환·재검증 결과 36개가 실행 ID를 제외하고 기존 기록과 일치했으며, 원본 25개 파일의 SHA-256도 같았다.
- 변환에는 Core 장면 검증기를 재사용했다. 사례 형식 오류는 필드 경로와 함께 기록하며, 장면 파일 읽기 권한 오류는 실행 실패로 전달되는 것을 회귀 시험으로 확인했다. `ae013cc` 이후 변경은 미커밋이다.
- 다음은 변경 범위와 시험 결과 확인, 커밋 승인, `converge` 재실행 순서다.

## 2026-12-15 15:58 · Codex · converge 재실행

- Phase 11을 `02cd144`에 커밋했다. Ubuntu headless 전체 시험 971개가 통과했고 실패·skip은 0개였다. 장면·Benchmark 관련 시험 134개도 통과했다.
- T055 회귀 사례에 더해 중복 장애물 이름, 크기 0, 비수치 방향값의 사례별 제외를 확인했다. 실제 Benchmark 36개 결과를 재현했고 원본 25개 파일의 SHA-256이 일치했다.
- 기능 요구사항 31개, 성공 기준 13개, 인수 시나리오 29개, 작업 55개와 헌법 I–VII를 대조한 결과 추가 발견 사항은 0건이었다. 수렴 결과를 검토할 수 있다.
