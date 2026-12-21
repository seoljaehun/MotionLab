# Contract: 통신 프로토콜 2 — Benchmark 목록과 사례 표시

`specs/003-windows-integration/contracts/protocol.md`(프로토콜 1)에서 바뀌는 부분만 적는다. 나머지(연결, 프레임, 순서, 명령,
중복, 단절)는 그대로다. 코드 정의는 `core/motionlab_protocol/` 한 곳이다.

**프로토콜 버전**: `2`. 목록과 장면 메시지의 필드 뜻이 바뀌므로 올린다. 버전이 다르면 기존 규칙대로 `reject(PROTOCOL_MISMATCH)`.

## `welcome.catalog`

`scenes`, `paths`는 프로토콜 1과 같은 뜻이다. 다음이 바뀐다.

- `scenes[*]`의 `source`가 `benchmark`인 항목은 사례 하나다. `key`는 `case/<type_id>/<case_id>`이고, `benchmark` 필드는
  `{type_id, case_id, display_name, description, motion_intent, approval_status, representative, expected_direct, physics_limited,
  start_q, reference_goal_q}`다. 프로토콜 1의 `comparison`, `reason_code`, `reason`, `uses`, `q_start`, `q_goal`은 없다.
- 새 필드 `benchmark`: `{types: [{order, type_id, title, case_keys: [...]}], show_review: bool}`. `case_keys`는 공식 사례 뒤에 검토
  후보 순서다. 검토 후보는 `show_review`가 `true`일 때만 들어간다.
- 오류가 있는 사례는 다른 항목처럼 `error`(`code`, `message`)를 가진다. `benchmark` 필드는 읽을 수 있는 만큼 채우고, 유형에 속하는지
  알 수 있으면 그 유형의 `case_keys`에 넣는다.

## `scene` 메시지

선택 필드 두 개를 더한다.

| 필드 | 내용 |
| --- | --- |
| `case` | Benchmark 사례일 때만. `{type_id, case_id, approval_status, physics_limited, goal_tcp_pose: {position, quaternion}, reference_goal_q}` |
| `appearance` | `{<장애물 이름>: [r, g, b, a]}`. Core가 팔레트 이름을 RGBA로 바꿔 보낸다. 없거나 빈 표면 기존 표시 색 |

## 명령

새 명령은 없다. 사례 선택은 `select_scene(key="case/<type_id>/<case_id>")`, 실행은 `start(path_id="<type_id>.<case_id>.reference"
또는 ".direct", mode)`다. 진행 중 실행이 있으면 기존대로 `INVALID_STATE`로 거절된다. 앱은 실행 중 사례 변경을 막으므로(아래 §화면) 정상 흐름에서는
이 거절이 나오지 않는다. 오류가 있는 사례를 고르면 그 사례의 `error` code와 이유로 거절된다(기존 규칙).

## 화면 (`specs/003-windows-integration/contracts/viewer.md`에 더함)

| 영역 | 항목 |
| --- | --- |
| 장면 | [유형] 선택, 유형별 사례 목록(표시 이름, "승인 대기"·"기구학 전용" 표시, 오류 사례는 code와 이유), 사례 설명·관찰 의도, 기대 직접 판정, [적용], [시작 자세 보기]·[목표 자세 보기](`start_q`, `reference_goal_q`) |
| 실행 | 사례의 경로 `reference`·`direct`와 용도. 기존 제어 그대로 |
| 3차원 | 목표 TCP 마커(물리 형상 없음, 기존 참조 TCP 표식과 다른 모양·색), 장애물은 `appearance` 색 |

- 유형을 바꾸면 사례 목록과 사례 설명을 비운다. 실행 중이면 사례 변경을 막고 "실행을 끝내야 사례를 바꿀 수 있음"을 알린다
  (기존 편집 잠금과 같은 규칙).
- 앱은 마지막으로 요청한 `key`와 다른 `scene`이나 그 응답을 받으면 선택 상태를 바꾸지 않는다.
- 사례 선택 응답을 받기 전에 통신이 끊기면 기존 단절 규칙대로 "연결 끊김"을 표시하고 실행 제어를 끈다. 선택 상태는 확정하지
  않으며, 다시 연결되면 `welcome`과 `scene`이 알려 주는 Core의 현재 장면을 표시한다(Core가 상태 정본).
