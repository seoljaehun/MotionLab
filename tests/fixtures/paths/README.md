# 경로 시험 fixture (specs/002-benchmark-path-execution T009)

형식은 `contracts/path-format.md`, 규칙은 `data-model.md §재생 입력`을 따른다. 모두 `configs/scenes/default.yaml`(장애물 없음) 위의
해석적 경로다. 출처는 `provenance.kind: test_fixture`, `basis: analytic`이다. 출처 규칙을 시험하는 파일은 예외다.
Home은 `ur5e.xml` keyframe `home`(`[-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0]` rad)이다.

- `valid_no_times.yaml`: Home → shoulder_pan +0.3 rad. 시간 정보가 없다.
- `valid_with_times.yaml`: Home 정지(0–0.5 s) → shoulder_pan +0.2 rad(0.5–1.5 s). `times: [0.0, 0.5, 1.5]`.
- `invalid_*.yaml`: 첫 줄 주석에 기대 오류 code와 필드를 적었다. 기대값 표는 `tests/unit/test_paths.py`에 있다.
  `invalid_out_of_limits.yaml`은 읽기는 성공하고, `validate_path`에서 `OUT_OF_RANGE`가 나야 한다.

`scene_id`의 해시는 장면 ID 정규화 규칙(001 `contracts/scene-schema.md`)으로 구한 기본 장면의 식별자다. 판정 기대값이 아니다.

## 기구학 fixture (T025, US2)

TCP 위치는 `ur5e.xml`의 고정 오프셋으로 정한다. Home에서 TCP는 World `(-0.134, 0.492, 0.488)` m다 — 접선 방향
`0.138 − 0.131 + 0.127 = 0.134`(shoulder·upper_arm·wrist_2 `pos`의 y), 반경 방향 `0.392 + 0.1 = 0.492`(forearm→wrist_1, attachment_site),
높이 `0.163 + 0.425 − 0.1 = 0.488`(shoulder, upper_arm→forearm, wrist_2→wrist_3). shoulder_pan 축은 World z축(원점 통과)이므로
pan을 `Δ`만큼 돌리면 로봇 전체가 강체로 돌고 TCP는 `Rz(Δ) · p_tcp(Home)`에 있다.

- `kin_pan_free_3wp.yaml`: 기본 장면(장애물 없음), Home → pan +1.2 → +2.4 rad. pan만 돌므로 Home과 같은 자세의 회전이고 판정은 Home과 같이
  `VALID`다. waypoint 3개라 구간 경계 표본(waypoint 1)을 한 번만 검사하는지 본다.
- `kin_pan_arc_probe.yaml` + `scenes/kin-arc-probe.yaml`: 같은 waypoint, 구(반지름 0.03 m)의 중심 = `Rz(1.8) · p_tcp(Home)` =
  `(-0.4487, -0.2423, 0.488)`. pan +1.8은 둘째 구간 `[+1.2, +2.4]`의 가운데(`s = 0.5`)다. 그 표본에서 TCP(wrist_3 flange 면 위 점)가
  구 중심에 있으므로 겹침이 0.03 m이고 무효다. 구 둘레에서 로봇이 닿는 pan 폭(손목 부근, 반지름 약 0.5 m에서 약 ±0.15 rad)은 구간 경계까지의
  각도 0.6 rad(호 길이 약 0.3 m)보다 훨씬 작으므로 첫째 구간과 둘째 구간의 양 끝 부근 표본은 무효가 아니다. 무효 표본은 둘째 구간
  안에만 있고, 그 뒤 표본도 끝까지 검사된다.
- `kin_start_in_probe.yaml` + `scenes/kin-home-probe.yaml`: 구 중심 = Home TCP. 첫 waypoint(Home)에서 TCP가 구 중심에 있어 첫 표본
  (`index = 0`)이 무효다.

`scene_id`의 해시는 판정 기대값이 아니고 장면 ID 정규화 규칙으로 구한 식별자다.

## 물리 fixture (T030, US3)

- `physics_hold.yaml`은 Home 정지, `physics_short_pan.yaml`은 Home에서 shoulder_pan만 +0.2 rad 움직인다. 짧은 경로는 마지막 step이
  정기 기록과 겹치지 않게 시간을 정했다.
- `physics_arc_box.yaml`의 상자는 Home TCP를 World z축으로 1.2 rad 돌린 위치에 있다. 같은 높이에서 pan만 +2.4 rad 도는 참조 경로의
  중간을 덮고, Home TCP는 상자 밖에 있다. 팔이 원호를 따라 회전하면 손목과 상자가 접촉한다.
- 시작 상태 거부에는 기존 `kin_start_in_probe.yaml`을 재사용한다. Home TCP가 장애물 안에 있는 장면이다.

## 베이스 충돌 fixture (005 T057)

`kin_base_hit.yaml`은 공식 Benchmark 유형에 없는 `base` 위반을 재생으로 확인하는 독립 입력이다. 기본 장면에서 shoulder_lift만 움직인다.
근거는 독립 기준 FK(`tests/reference/ref_kinematics.py`)의 wrist_1 원점과 형상 치수다. 이 자세들에서 wrist_1 캡슐(반지름 0.04 m)의 축은
World x축과 거의 나란하고, 베이스 원통은 반지름 0.0755 m, 윗면 높이 0.0991 m다.

- 시작(-1.0 rad): 축이 y = 0.137, z = 0.140 m. 원통 옆면까지 수평 여유는 0.137 − 0.0755 − 0.04 = 0.021 m로 떨어져 있다.
- 끝(-0.5 rad, `tests/integration/_collision_cases.py`의 `BASE_Q`): 축이 y = 0.109, z = 0.077 m로 원통 높이 안에 있고,
  0.109 − 0.0755 − 0.04 = −0.007 m라 겹친다.
