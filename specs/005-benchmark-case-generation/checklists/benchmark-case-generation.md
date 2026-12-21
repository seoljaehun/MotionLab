# Requirements Quality Checklist: Benchmark 제작 및 실행 통합

**Purpose**: 구현 전에 spec·plan의 요구가 완전하고 명확하며 서로 맞는지 검토한다(요구의 단위 시험).
**Created**: 2026-12-21
**Feature**: [spec.md](../spec.md), [plan.md](../plan.md)
**Depth / Audience**: Standard / 검토자(PR). 중점: 사례 생성·검증의 판정 규칙, 선택·로드 연동과 E01 전환.

## Requirement Completeness

- [x] CHK001 10개 유형마다 "대표 사례"가 몇 개이고 어떤 직접 연결 판정을 가져야 하는지 정의돼 있는가? [Completeness, Spec §FR-001, Plan research R14-2]
- [x] CHK002 `tabletop`처럼 사례별로 기대 직접 판정이 다른 유형에서 판정을 누가 언제 정하는지 적혀 있는가? [Gap, data-model §BenchmarkType]
- [x] CHK003 공식 참조 경로의 최소 여유 거리 기준이 시험 전에 확정돼 있는가? [Completeness, research R14-1, 헌법 III]
- [x] CHK004 사례 실측치(FR-019)마다 단위와 계산 방법(예: 방향 변화, TCP 경로 길이, 우회량)이 정의돼 있는가? [Clarity, Spec §FR-019, data-model §CaseValidation]
- [x] CHK005 검토 목록에서 공식 카탈로그로 옮길 때 바뀌는 필드와 다시 확인할 항목이 정의돼 있는가? [Completeness, Spec §FR-026, data-model 상태 전이]
- [x] CHK006 사용자 결정 중 "수정"과 "교체"의 차이와 각각의 후속 처리(재검증 범위)가 정의돼 있는가? [Clarity, Spec US3-3]
- [x] CHK007 공통 입력의 `constraints`(요청 제약)가 무엇을 담는지, 비어 있는 것이 의도인지 적혀 있는가? [Gap, Spec §FR-023, data-model §BenchmarkCase]
- [x] CHK008 외부 Benchmark를 개념 참고한 경우 기록 위치와 형식이 정의돼 있는가? [Completeness, Spec §FR-005, contracts/casegen-cli.md]
- [x] CHK009 유형별 검토 보고에 들어갈 "핵심 실측치"의 목록이 정해져 있는가? [Clarity, Spec §FR-033]

## Requirement Clarity

- [x] CHK010 "의미 있게 구별되는 사례"와 "의미 있는 다양성"을 판단할 기준(측정값 또는 사용자 판단)이 명시돼 있는가? [Ambiguity, Spec §FR-002]
- [x] CHK011 "인위적 미세 간극", "관절 한계에 가까운 억지 자세"가 측정 가능한 기준으로 정의돼 있거나 사용자 판단 항목으로 명시돼 있는가? [Ambiguity, Spec US3-4]
- [x] CHK012 "단순하고 보수적인 시간표 규칙"이 특정 규칙·값으로 확정돼 있는가? [Clarity, Spec §FR-015, research R7]
- [x] CHK013 직접 연결의 `INTENT_MISMATCH`(다른 종류의 위반) 판정에서 위반 범주가 여러 개 섞인 경우의 규칙이 정의돼 있는가? [Ambiguity, research R4]
- [x] CHK014 무광 환경 색과 "상태·충돌 표시 색과 구별"이 확인 가능한 조건으로 정의돼 있는가? [Measurability, Spec §FR-003]
- [x] CHK015 탐색 시간 상한(330 s)에 하위 프로세스 시작·종료 시간이 포함되는지 명확한가? [Clarity, Spec §FR-009, research R5]

## Requirement Consistency

- [x] CHK016 spec Clarifications의 "검토 전 물리 확정"과 FR-017의 PENDING 정의, data-model 상태 전이가 서로 맞는가? [Consistency, Spec §FR-017]
- [x] CHK017 카탈로그의 필수 논리 필드(FR-021)와 data-model·catalog-format 예시의 필드 이름이 일치하는가? [Consistency, Spec §FR-021]
- [x] CHK018 직접 연결 경로의 `purpose`(normal/expected_collision)가 기존 경로 계약의 용도 정의와 맞는가? [Consistency, contracts/catalog-format.md]
- [x] CHK019 서비스 설정에서 기존 `benchmark` 키를 거부하는 것과 SC-007의 "기존 시험 의도 유지"가 충돌하지 않도록 영향받는 시험이 목록에 있는가? [Consistency, research R13]
- [x] CHK020 "활성 실행 참조"의 정의가 spec FR-037·SC-006과 research R13에서 같은 범위를 가리키는가? [Consistency]
- [x] CHK021 프로토콜 2로 버전을 올리는 것이 기존 Windows 시험·Viewer 설정과 함께 갱신되도록 범위에 들어 있는가? [Consistency, Plan Complexity Tracking]

## Acceptance Criteria Quality

- [x] CHK022 SC-001~SC-010이 각각 자동 시험, 기록 대조, 사용자 확인 중 어떤 방법으로 판정되는지 정해져 있는가? [Measurability]
- [x] CHK023 공식 사례 재검증(SC-010)의 "저장된 증거와 일치"가 어떤 필드를 비교하고 어떤 메타데이터를 제외하는지 정의돼 있는가? [Clarity, Spec §SC-010]
- [x] CHK024 Windows 실화면 확인 항목(SC-005)의 오류 입력 사례 목록이 완전한가(누락·잘못된 ID·해시 불일치·설정 불일치·통신 오류)? [Coverage, Spec §SC-005]
- [x] CHK025 기존 시험을 E01에서 새 입력으로 바꿀 때 "검증 의도와 수용 기준 유지"를 확인하는 방법이 정의돼 있는가? [Measurability, Spec §FR-036]

## Scenario & Edge Case Coverage

- [x] CHK026 한 유형에서 후보가 모두 `UNRESOLVED`이거나 승인 사례가 2개 미만이 될 때의 진행 규칙이 정의돼 있는가? [Coverage, Spec Edge Cases]
- [x] CHK027 승인 뒤 공통 설정(정책·허용차) 해시가 바뀌는 경우의 처리(카탈로그 거부, 재검증 범위)가 정의돼 있는가? [Edge Case, data-model §CaseApproval]
- [x] CHK028 사례 로드 중 통신이 끊기거나 실행이 진행 중일 때의 화면·상태 요구가 정의돼 있는가? [Exception Flow, contracts/catalog-protocol.md]
- [x] CHK029 검토 목록 표시를 켠 상태와 끈 상태 각각에서 목록 요구가 정의돼 있는가? [Coverage, Spec US2-1]
- [x] CHK030 탐색 시도 프로세스가 비정상 종료(신호, 메모리 부족)한 경우의 분류와 기록이 정의돼 있는가? [Exception Flow, research R5]
- [x] CHK031 정리(shortcut) 후 검증 실패 시 정리 전 경로로 되돌리는 규칙이 정의돼 있는가? [Recovery, Spec Edge Cases]

## Non-Functional, Dependencies & Assumptions

- [x] CHK032 오프라인 제작 도구의 OMPL 의존 분리가 정적 검사와 실행 검사 두 방법으로 요구돼 있는가? [Coverage, Spec §FR-011, research R3]
- [x] CHK033 OMPL 환경 확인에서 실패했을 때 사용자에게 보고할 항목(패키지, 버전, 이유)이 정의돼 있는가? [Completeness, Spec §FR-012]
- [x] CHK034 seed 재현성의 한계(시간 제한 탐색)가 문서화되고 재현 자산이 승인된 경로 파일로 정해져 있는가? [Assumption, Spec Edge Cases]
- [x] CHK035 이 기능이 바꾸는 이전 단계 계약(경로 출처 kind, 통신 프로토콜, 서비스 설정, Viewer 화면)이 모두 목록으로 정리돼 있고 docflow 반영 안내 대상인지 표시돼 있는가? [Traceability, Plan Complexity Tracking]
- [x] CHK036 사례 제작 중 Core 계약·충돌 정책을 바꿔야 하는 상황이 나오면 멈추고 영향 분석한다는 요구가 있는가? [Coverage, Spec §FR-004]

## Notes

- 체크 표시는 검토자가 한다. 이 목록은 요구의 품질을 묻는 것이며 구현 확인 목록이 아니다.
