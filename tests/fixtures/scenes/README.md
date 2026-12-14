# 장면 시험 fixture (T026)

형식은 `specs/001-core-foundation/contracts/scene-schema.md`, 규칙은 `data-model.md §장면`을 따른다.

- `valid_*.yaml`: 불러와야 하는 장면. 겹침(로봇·장애물·베이스 원통)은 로드 오류가 아니다(판정은 US4).
- `invalid_*.yaml`: `INVALID_SCENE`이어야 하는 장면. 기대 필드 경로는 `tests/unit/test_scene_definition.py`의 표에 둔다.
