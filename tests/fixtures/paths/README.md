# 경로 시험 fixture (specs/002-benchmark-path-execution T009)

형식은 `contracts/path-format.md`, 규칙은 `data-model.md §재생 입력`을 따른다. 모두 `configs/scenes/default.yaml`(장애물 없음) 위의
해석적 경로다. 출처는 `provenance.kind: test_fixture`, `basis: analytic`이다. 출처 규칙을 시험하는 파일은 예외다.
Home은 `ur5e.xml` keyframe `home`(`[-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0]` rad)이다.

- `valid_no_times.yaml`: Home → shoulder_pan +0.3 rad. 시간 정보가 없다.
- `valid_with_times.yaml`: Home 정지(0–0.5 s) → shoulder_pan +0.2 rad(0.5–1.5 s). `times: [0.0, 0.5, 1.5]`.
- `invalid_*.yaml`: 첫 줄 주석에 기대 오류 code와 필드를 적었다. 기대값 표는 `tests/unit/test_paths.py`에 있다.
  `invalid_out_of_limits.yaml`은 읽기는 성공하고, `validate_path`에서 `OUT_OF_RANGE`가 나야 한다.

`scene_id`의 해시는 장면 ID 정규화 규칙(001 `contracts/scene-schema.md`)으로 구한 기본 장면의 식별자다. 판정 기대값이 아니다.
