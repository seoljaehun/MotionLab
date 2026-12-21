# MotionLab Core — 결정 기록

> **문서 상태** — 확정  
> **갱신일** — 2026-12-21\
> **근거** — `MOTIONLAB-PROJECT-BRIEF.md` §1–4, 2026-12-13 사용자 승인, 2026-12-21 첨부 `MotionLab-Benchmark-Case-Generation-Specification.md` 및 사용자 승인

## DEC-001 — 단일 Menagerie UR5e와 원본 MuJoCo 모델을 기준으로 사용

- **상태** — 확정
- **맥락** — 계산, 충돌 검증, 시각화가 같은 로봇 정의를 따라야 한다.
- **범위에서 제외된 접근** — 복수 로봇 플랫폼과 실물 장치 연동.
- **결정과 이유** — 단일 Menagerie UR5e의 원본 자산과 물리·구동 특성을 유지한다. 이 모델을 공통 기준으로 삼아 동일 관절 상태와 장면을 반복 검증한다.
- **영향** — [FR-002](requirements.md), [CON-002](requirements.md), [로봇 모델 정본](architecture.md#구성요소-간-약속).

## DEC-002 — Ubuntu Core와 Windows 네이티브 Visualization의 책임 분리

- **상태** — 확정
- **맥락** — 사용자는 GUI를 닫은 상태에서도 계산과 시험을 실행할 수 있어야 하며, 실제 사용자 화면은 Windows에 필요하다.
- **범위에서 제외된 접근** — Ubuntu GUI를 정식 사용자 화면으로 개발하는 구성.
- **결정과 이유** — Ubuntu Core가 상태·계산·판정을 맡고 Windows가 사용자 입력·표시를 맡는다. 이 구조로 headless 실행과 실제 화면 조작을 둘 다 지원한다.
- **영향** — [FR-001](requirements.md), [FR-005](requirements.md), [NFR-004](requirements.md), [CON-001](requirements.md).

## DEC-003 — 기구학적 재생과 물리 기반 실행을 별도 모드로 제공

- **상태** — 확정
- **맥락** — 참조 관절각을 적용했을 때의 기하학적 판정과 실제 물리 적분 중의 운동·접촉은 서로 다른 검증 결과다.
- **범위에서 제외된 접근** — 별도 제어기 및 중력·마찰 보상 알고리즘 도입.
- **결정과 이유** — 참조 상태 직접 적용과 원본 액추에이터 기반 물리 시간 진행을 별도 모드로 제공한다. 각 모드에서 관찰할 상태와 합격 조건을 구분한다.
- **영향** — [FR-004](requirements.md), [실행 모드와 시간 규약](architecture.md#구성요소-간-약속).

## DEC-004 — Benchmark를 독립 검증 자산으로 관리

- **상태** — 확정(독립 자산 관리 및 Core 판정 기준 보존). 공식 사례의 확보 방식은 5단계에서 [DEC-005](#dec-005--motionlab-공식-공통-benchmark-구축)로 대체한다.
- **맥락** — 기존 자료를 재사용하려면 신규 Core의 모델·단위·충돌 기준으로 다시 확인해야 한다.
- **범위에서 제외된 접근** — 기존 기대 결과에 맞춰 Core의 공통 판정 기준을 조정하는 방식.
- **결정과 이유** — 승인된 최종 데이터에서 필요한 자산을 선정하고, 원본을 보존한 상태로 변환·재검증한다. 이 방식으로 출처를 추적하고 임의 장면에서도 Core를 실행할 수 있게 한다.
- **영향** — [FR-001](requirements.md), [FR-006](requirements.md), [CON-004](requirements.md), [Benchmark 책임](architecture.md#구성요소).

## DEC-005 — MotionLab 공식 공통 Benchmark 구축

- **상태** — 확정(2026-12-21 사용자 승인, Benchmark 제작 명세 §1–3, §8–10)
- **맥락** — Core와 향후 Classical Baseline의 성능을 일관된 조건에서 검증·비교하기 위해 대표적인 UR5e 이동과 작업 공간 접근을 폭넓게 다루는 공식 사례 집합이 필요하다.
- **대안** — 기존 E01 기반 공식 사례의 지속 사용, 외부 Benchmark 자산 도입, MotionLab 자체 공식 사례 제작.
- **결정과 이유** — MotionLab의 기존 모델·장면·충돌 계약에 맞는 공식 공통 Benchmark를 독립 제작하고 기존 E01 공식 사례 및 전용 활성 참조를 교체한다. 유형별로 실제 실행 가능성과 시각적 대표성을 검증하여 사용자 승인된 사례를 공식 자산으로 관리한다. 참조 경로는 오프라인 제작 과정에서 확보한다. 이를 통해 공통 입력의 대표성·재현성과 실행 가능성을 확보한다.
- **영향** — [FR-006](requirements.md)–[FR-009](requirements.md), [CON-006](requirements.md), [Benchmark 책임](architecture.md#구성요소), [5단계 로드맵](roadmap.md#단계). 1~4단계의 검증 기록 및 DEC-004의 원본 보존과 Core 판정 기준 보존 원칙은 유효하다.
