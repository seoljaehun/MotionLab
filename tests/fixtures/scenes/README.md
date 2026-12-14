# 장면 시험 fixture (T026)

형식은 `specs/001-core-foundation/contracts/scene-schema.md`, 규칙은 `data-model.md §장면`을 따른다.

- `valid_*.yaml`: 불러와야 하는 장면. 겹침(로봇·장애물·베이스 원통)은 로드 오류가 아니다(판정은 US4).
- `invalid_*.yaml`: `INVALID_SCENE`이어야 하는 장면. 기대 필드 경로는 `tests/unit/test_scene_definition.py`의 표에 둔다.
- `collision_*.yaml`: US4 판정 시험(T034)용 장면. Home에서 forearm_link 캡슐 위 구(`probe`)가 닿음(−10 mm)·근접(1 mm, margin 이내)·떨어짐(50 mm)이고, `collision_thin_wall`은 shoulder_pan을 Home ± 0.6 rad로 돌리는 구간의 중간에서만 팔과 겹치는 얇은 판이다. 사용처는 `tests/integration/test_collision_*.py`.
- `contact_block_in_reach.yaml`: US5 접촉력 시험(T044)용 장면. Home에서는 닿지 않고, shoulder_pan 목표를 Home + 0.5 rad로 주고 진행하면 wrist_2_link가 상자(`block`)를 민다. 사용처는 `tests/integration/test_contacts.py`.
