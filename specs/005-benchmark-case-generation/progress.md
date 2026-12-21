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
