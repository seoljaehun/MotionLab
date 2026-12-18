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
