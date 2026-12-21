# 작업 기록 — 005-benchmark-case-generation

## 2026-12-21 20:57 · Claude Code · 실행 A (specify → clarify)
- 상태: `main`(`8ea57c94d`)에서 기능 브랜치 `005-benchmark-case-generation`을 만들고 spec·품질 체크리스트 작성, clarify 3문항 반영. `.specify/feature.json`을 005로 전환. 착수 문서 `kickoff/benchmark-case-generation.md`는 미추적 상태로 받음. 전부 미커밋.
- 결정: 사용자 승인 결정은 사용자가 밝힌 내용을 제작자가 원문·일시와 함께 옮겨 적는다(spec Assumptions, 질문 없이 기본값으로 둠).
- 다음: 커밋 승인 → 실행 B. plan에서 정할 것: 공식 카탈로그·검토 목록 형식과 선택·로드 공유 계약(`docs/architecture.md §위험과 미결정`의 이 기능 몫, 확정 후 docflow Update 안내), E01 활성 참조 조사, OMPL 환경 확인.

## 2026-12-21 (시각 미기록) · Claude Code · 실행 B (plan 조사 중)
- 상태: plan 템플릿 복사, 기존 계약·카탈로그 로더·E01 참조 조사 중. OMPL 2.0.2(`motionlab` env, Python 3.14.8, MuJoCo 3.17.0) import·RRT-Connect·PRM 정확해·콜백·MotionValidator 하위 클래스 동작 확인. `RNG.setSeed`는 프로세스에서 RNG 사용 전 한 번만 유효, 종료 시 nanobind leak 경고(종료 코드 0). 미커밋.
- 대기: 현행 Windows 앱·통신 계약에 속도 조절·seek가 없음(1배속 고정). spec FR-029·US2가 이를 "기존 기능"으로 적어 사용자 결정 필요. 추천: 범위에서 제외하고 spec을 현행 제어(시작·일시정지·재개·정지·초기화)로 고침.
- 다음: 답을 받아 spec 수정(필요 시) 후 plan 계속.
- 결정(위 대기의 답): 배속·seek는 범위에서 제외(사용자 선택). spec Clarifications·FR-029·US2-3에 반영.

## 2026-12-21 21:08 · Claude Code · 실행 B 멈춤 (plan → checklist → tasks → analyze)
- 상태: plan·research·data-model·contracts 3개·quickstart·checklists/benchmark-case-generation.md(36항목)·tasks.md(66 task) 작성. analyze CRITICAL 0. 전부 미커밋.
- 결정: 착수 문서가 위임한 항목을 research R5(seed 101/202/303, 404/505, 시도별 프로세스), R9(YAML 배치), R10(`benchmark_generated` kind), R12(프로토콜 2, 새 명령 없음)로 정함.
- 대기: (1) research R14 수용 기준 두 개 사용자 결정 — 최소 여유 거리 0.02 m(`replay.min_clearance_m`) 적용·좁은 사례 예외 승인, 대표 회피 사례 범위(추천: 기본안 그대로). tasks T004, Phase 5 시작 조건. (2) analyze HIGH H1 = 위 (1). 처리 전 실행 C의 Phase 5 착수 금지.
- 다음: 커밋 승인 → analyze MEDIUM 지적 처리 여부 결정 → 실행 C(Phase 1부터).

## 2026-12-21 21:38 · Claude Code · 실행 B 후속 (사용자 답 반영)
- 결정: 대기 (1)의 답 — 최소 여유 거리 0.02 m, 예외 없음, 좁은 공간은 양옆 여유를 0.02 m보다 크게 설계(사용자 원문: "최소 여우 거리는 0.02m로 하고 narrow 같은 경우는 애초에 유형 및 case를 만들 때 양옆 여유를 0.02m 보다 크게 설계해서 경로우회를 할 때 여유거리가 0.02m보다 작아지지 않게 해줘. 예외는 없어."). 대표 회피 사례 범위는 추천안 그대로("너가 추천한대로 진행해줘"). spec Clarifications·FR-014·SC-002·SC-004·US3-5, research R5·R14, data-model, plan, tasks T004·T022·T046에 반영. 탐색 단계 상태·edge 판정에도 0.02 m 여유를 요구하도록 R5를 정함(Core 정책 설정은 그대로). analyze H1 해소.
- 대기: analyze MEDIUM M1–M5 처리 여부(사용자 결정, 자동 수정 안 함).
- 다음: 커밋 승인 → 실행 C(Phase 1부터).

## 2026-12-21 21:43 · Claude Code · 실행 B 후속 (analyze 지적 보완)
- 요청: "analyze 지적 7개 모두 적절하게 보완 및 처리해줘."
- H1: 앞 항목에서 해소(R14 사용자 결정).
- M1: spec FR-003에 확인 가능한 색 기준(팔레트 4색, 비교 대상 색과 RGB 거리 ≥ 0.25, 실화면 승인이 최종) 추가. data-model §팔레트, catalog-format `palette`, 새 시험 task T009. 계산값은 최소 0.261(beige–linkgray), 팔레트끼리 0.289. 목표 TCP 마커 색 0.85,0.25,0.75는 새로 정한 값.
- M2: spec FR-024에 참조 위치 제한(`benchmark/scenes/`·`benchmark/cases/` 밖 거부), catalog-format 규칙, T007·T008 오류 자산·시험 추가.
- M3: T011(서비스 재전송·연속 선택), T015(presenter 단위 시험 선행), T016(Windows 연속 선택·연타) 보강.
- M4: spec FR-006에 사례별 기대 판정 결정 주체·시점(제작자가 직접 연결 실행 전 고정, 사용자 승인으로 확정) 추가. data-model, T020, T043 반영.
- M5: plan §이전 단계 계약 변경과 docflow 반영 표 추가, T018을 impact.md 형식 보고로 구체화.
- L1: tasks에 Requirement Coverage 표(FR-001–FR-039, SC-001–SC-010) 추가.
- task 번호: 팔레트 시험을 Phase 2에 넣어 T001–T067로 다시 매김(이전 T009–T066 → T010–T067).
- 체크리스트 CHK001·CHK002·CHK003·CHK014를 충족으로 표시.
- 다음: 커밋 승인 → 실행 C(Phase 1부터).

## 2026-12-21 21:49 · Claude Code · 체크리스트 확인
- 요청: "체크리스트 확인 및 체크 진행해줘."
- `checklists/benchmark-case-generation.md` 36개 항목을 spec·research·data-model·contracts·tasks와 대조. 이미 충족: CHK001–003, 012, 014, 018, 024, 025, 029, 031–035. 나머지는 근거가 없거나 모호해 보완 후 체크.
- 보완(에이전트 결정, 사용자 결정이 필요한 항목 없음):
  - spec: FR-002(구별·억지 자세는 사용자 판단 항목 + 보조 실측치), FR-004(계약 변경 필요 시 멈춤), FR-037(활성 실행 참조 정의), Edge Cases(승인 2개 미달 시 멈춤, 승인 뒤 공통 설정 해시 변경).
  - research: R4(직접 연결 위반 범주는 조밀 표본 전 구간 집합, 섞이면 `INTENT_MISMATCH`), R5(330 s = `solve` 시간 한계 합, 비정상 종료 `ERROR`, 정리 실패 시 정리 전 경로), R13(이전 설정 키 서비스 시험, 프로토콜 1 고정 Viewer 시험 추가).
  - data-model: FR-021 필드 대응, 사용자 결정별 처리(수정·교체·제외), 승격 규칙, `constraints` 의도, `external_refs`, `auto_result` 범위(물리 제외), 실측치 계산식, 관절 한계 여유, 재검증 대조 규칙, 검토 보고 핵심 실측치.
  - contracts: 실행 중 사례 변경은 앱이 막음(자동 stop 문장 삭제), 선택 중 통신 단절 처리, CLI 승격·대조 규칙 연결.
  - tasks: T012, T015, T020, T022, T023, T032 보강, 성공 기준 판정 방법 표.
- 체크리스트 36/36 체크.
- 다음: 커밋 승인 → 실행 C(Phase 1부터).

## 2026-12-21 22:00 · Claude Code · 실행 C Phase 1 (T001–T004)
- 상태: Phase 1 완료, 미커밋. 기준선 전체 시험 1,461 통과·skip 0(`validation/preflight.md`).
- 결정: 착수 전 확인에서 `spec.md`(a929465)가 `plan.md`(4f2f39b)보다 늦게 커밋됐으나, 바뀐 내용은 체크리스트 보완 문구(FR-002·004·037, Edge Cases)이고 설계 문서도 같은 커밋에서 갱신돼 plan에 영향 없음으로 판단, plan 재실행 안 함. docflow·헌법은 spec보다 이전(20:43)이라 영향 분석 불필요.
- 결정: E01 조사에서 R13 표에 없던 활성 참조 7개 파일 발견(`e01-inventory.md` 표시). R13의 활성 범위 정의에 이미 들어 있어 설계 변경 없이 Phase 6에서 처리.
- 대기: `tests/unit/test_paths.py`가 쓰는 `tests/fixtures/paths/invalid_trace_ref_*.yaml`의 갈래(R13은 과거 증거로 분류). 추천: 활성으로 보고 새 출처 표기로 교체. Phase 6(T057 무렵) 착수 전 확정.
- 다음: 커밋 승인 → 실행 C Phase 2.
