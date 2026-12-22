# Contract: 사례 제작·검증 도구 CLI

오프라인 제작 도구 `motionlab_casegen`의 명령이다. Ubuntu `motionlab` conda 환경에서만 실행한다(OMPL 필요). Core와 서비스는 이
패키지를 import하지 않는다(research R3).

```bash
PY=/home/seolj/miniforge3/envs/motionlab/bin/python
PYTHONPATH=core:benchmark $PY -m motionlab_casegen <명령> [인자]
```

| 명령 | 입력 | 하는 일 | 종료 코드 |
| --- | --- | --- | --- |
| `env-check` | — | OMPL·MuJoCo·NumPy·Python 버전, import, RRT-Connect·PRM 최소 실행, 콜백·seed 확인 결과를 출력하고 `experiment/benchmark-generation/env-check.yaml`에 기록 | 0 정상, 1 실패 |
| `direct` | 후보 파일 | 끝점 검증, FK 목표 Pose 계산, 직접 연결 판정과 유형 의도 비교 | 0 판정 완료, 2 입력 오류 |
| `plan` | 후보 파일 | 직접 연결이 의도한 `BLOCKED`일 때만 research R5 절차로 탐색. 시도마다 하위 프로세스 | 0 정확해 채택, 3 `UNRESOLVED`, 2 입력 오류 |
| `validate` | 후보 파일 또는 사례 폴더 | Core 구간 검사, 조밀 검증, 시간표, 저장 후 재로딩 재검증, 기구학·물리 실행, 실측치 계산, `validation.yaml` 작성 | 0 `PASS`, 1 `FAIL` |
| `promote-review` | 사례 폴더 | `auto_result: PASS`이고 물리 결과가 `PASS`·`FAIL`로 확정된 사례를 `review.yaml`에 등록 | 0, 1 조건 불충족 |
| `record-approval` | 사례 폴더, 결정, 원문 | `approval.yaml` 작성. 결정별 처리는 data-model §사용자 결정별 처리, 승인이면 §승격 확인 뒤 카탈로그로 옮김 | 0, 1 승격 확인 실패 |
| `revalidate-catalog` | 카탈로그 | 공식 사례 전체를 다시 검증해 저장된 `validation.yaml`과 대조(data-model §다시 검증할 때의 대조) | 0 일치, 1 불일치 |
| `type-report` | 유형 ID | `benchmark/validation/<type_id>-review.md` 작성 | 0 |

## 후보 파일

`experiment/benchmark-generation/<type_id>/<case_id>/candidate.yaml`: `type_id`, `case_id`, 표시 정보, `representative`, 장면 파일,
`start_q`, `reference_goal_q`, `expected_direct`(근거 포함), `appearance`, `passage`(통로를 이루는 장애물
`{width: [a, b], height?: [a, b], length?: {obstacle, axis}}`, `narrow-passage`는 필수), (선택) 참고한 외부 Benchmark 링크와 개념. 외부 참고는
`validation.yaml`의 `external_refs`로 옮긴다.

## 공통 규칙

- 모든 명령은 실행 명령·환경·시각·Git 커밋을 결과 기록에 남긴다.
- 결과 판정은 표준 출력의 요약과 기록 파일이 같아야 한다. 실패·`UNRESOLVED`·오류·미완료를 서로 다른 문구와 종료 코드로 구분한다.
- 시도 하위 프로세스의 stderr(OMPL 로그, nanobind 경고 포함)는 시도 폴더에 저장한다.
