# Phase 8 정상 경로 승인 자료

2026-12-14 프로젝트 사용자가 장애물 배치 3종의 경로 6개를 T047 정상 재생 합격 시험에 사용하도록 승인했다.
FREE 경로 4개는 모두 장애물이 없는 같은 배치다.
모든 거리는 기존 충돌 정책의 기구학 재생 표본에서 측정했다.
기준 거리는 R13의 고정 형상 쌍 두 개를 제외한 거리이며 승인 하한은 20 mm다. 전체 최소 거리는 그 두 쌍을 포함한다.
[2026-12-14 사용자 승인과 측정 범위](research.md#r13-정량-값-확정--2026-12-14-사용자-승인)

## 경로별 재검증

| 경로 ID | Core 판정 | 표본 수 | 기준 거리 (mm) | 기준 형상 쌍 | 전체 최소 거리 (mm) | 전체 최소 형상 쌍 | 20 mm 충족 | 실행 기록 |
| --- | --- | ---: | ---: | --- | ---: | --- | --- | --- |
| [dev-free-long-complex-direct](../../benchmark/e01_v6/paths/dev-free-long-complex-direct.yaml) | `VALID` | 300 | 37.345718 | `floor / wrist_3_link/0` | 3.000000 | `floor / shoulder_link/0` | 충족 | [기록 폴더](../../runs/phase-8-kinematic/candidates/20261214T123347Z-36404d/) |
| [dev-free-long-simple-direct](../../benchmark/e01_v6/paths/dev-free-long-simple-direct.yaml) | `VALID` | 172 | 39.364886 | `pose_base_proxy / upper_arm_link/1` | 3.000000 | `floor / shoulder_link/0` | 충족 | [기록 폴더](../../runs/phase-8-kinematic/candidates/20261214T123348Z-d3172a/) |
| [dev-free-short-complex-direct](../../benchmark/e01_v6/paths/dev-free-short-complex-direct.yaml) | `VALID` | 143 | 39.364886 | `pose_base_proxy / upper_arm_link/1` | 3.000000 | `floor / shoulder_link/0` | 충족 | [기록 폴더](../../runs/phase-8-kinematic/candidates/20261214T123349Z-2f52ba/) |
| [dev-free-short-simple-direct](../../benchmark/e01_v6/paths/dev-free-short-simple-direct.yaml) | `VALID` | 157 | 39.364886 | `pose_base_proxy / upper_arm_link/1` | 3.000000 | `floor / shoulder_link/0` | 충족 | [기록 폴더](../../runs/phase-8-kinematic/candidates/20261214T123349Z-c1e11a/) |
| [dev-obs-box-simple-via-1](../../benchmark/e01_v6/paths/dev-obs-box-simple-via-1.yaml) | `VALID` | 331 | 29.498479 | `pose_obstacle_1 / wrist_2_link/1` | 3.000000 | `floor / shoulder_link/0` | 충족 | [기록 폴더](../../runs/phase-8-kinematic/candidates/20261214T124347Z-7359f9/) |
| [dev-obs-cyl-simple-via-1](../../benchmark/e01_v6/paths/dev-obs-cyl-simple-via-1.yaml) | `VALID` | 593 | 39.364886 | `pose_base_proxy / upper_arm_link/1` | 3.000000 | `floor / shoulder_link/0` | 충족 | [기록 폴더](../../runs/phase-8-kinematic/candidates/20261214T124433Z-fe4b8d/) |

## 장면의 장애물

위치와 크기의 단위는 m다. BOX는 각 축의 반길이, CYL은 반지름과 반높이를 적었다. 두 장애물의 방향은 단위 Quaternion이다.

| 장면 | 장애물 | 형상 | 위치 (x, y, z) | 장면 파일의 크기 |
| --- | --- | --- | --- | --- |
| FREE 4종 | 없음 | | | |
| [dev-obs-box-simple](../../benchmark/e01_v6/scenes/dev-obs-box-simple.yaml) | `pose_obstacle_1` | box | `[0.09061203496450887, 0.09598848976419883, 1.00842788032176]` | `[0.04, 0.04, 0.04]` |
| [dev-obs-cyl-simple](../../benchmark/e01_v6/scenes/dev-obs-cyl-simple.yaml) | `pose_obstacle_1` | cylinder | `[-0.33277316785830324, 0.19174418068538726, 0.8044818998681671]` | `[0.04, 0.05]` |

## Waypoint와 TCP 좌표

관절 좌표는 J1–J6 순서와 rad 단위를 따른다. TCP 좌표는 World 기준이며 단위는 m다.
표에는 소수점 여섯 자리까지 표시했다. 경로 YAML과 실행 기록에서 원래 정밀도를 확인할 수 있다.

| 경로 ID | Waypoint | 관절 좌표 (rad) | TCP (x, y, z) |
| --- | --- | --- | --- |
| `dev-free-long-complex-direct` | 시작 | (-2.448098, -1.786989, 2.107097, -0.613915, -1.964033, 0.233651) | (0.109151, 0.215151, 0.332292) |
| `dev-free-long-complex-direct` | 목표 | (-2.197557, -0.907935, 1.838702, -2.104157, -1.386073, -0.479508) | (0.199068, 0.534673, 0.054244) |
| `dev-free-long-simple-direct` | 시작 | (-1.266332, -1.981048, 1.980765, -0.798452, -0.869959, -0.603206) | (-0.261551, 0.170243, 0.428323) |
| `dev-free-long-simple-direct` | 목표 | (-1.303279, -1.514248, 1.546881, -1.653440, -1.403581, -0.013850) | (-0.282904, 0.462276, 0.481048) |
| `dev-free-short-complex-direct` | 시작 | (-1.995133, -1.200093, 1.135704, -1.053798, -0.472183, 0.196313) | (0.050010, 0.652470, 0.499719) |
| `dev-free-short-complex-direct` | 목표 | (-2.087100, -1.907867, 1.532594, -1.687139, -0.843082, -0.244265) | (-0.002796, 0.401251, 0.689141) |
| `dev-free-short-simple-direct` | 시작 | (-1.642323, -2.259964, 1.756379, -1.613705, -1.096623, -0.129810) | (-0.164568, 0.217068, 0.656132) |
| `dev-free-short-simple-direct` | 목표 | (-1.514564, -1.481365, 1.542356, -1.498564, -1.748246, -0.248304) | (-0.145124, 0.507915, 0.451567) |
| `dev-obs-box-simple-via-1` | 시작 | (-2.916787, -2.901601, 0.685539, -1.377429, -2.203992, 1.377782) | (-0.620805, -0.065201, 0.702369) |
| `dev-obs-box-simple-via-1` | 경유 1 | (-2.850000, -1.900000, 1.500000, -1.900000, -2.100000, 0.600000) | (0.316716, 0.182258, 0.720087) |
| `dev-obs-box-simple-via-1` | 목표 | (-2.791883, -1.334364, 0.855492, -2.286500, -2.009014, 0.054237) | (0.502637, 0.280778, 0.816538) |
| `dev-obs-cyl-simple-via-1` | 시작 | (-1.709351, -2.896771, 1.118557, -1.629887, -0.676002, 1.429102) | (-0.273374, -0.425351, 0.762558) |
| `dev-obs-cyl-simple-via-1` | 경유 1 | (-1.700000, -1.350000, 1.130000, -1.700000, -1.520000, -0.600000) | (-0.060126, 0.616652, 0.603600) |
| `dev-obs-cyl-simple-via-1` | 목표 | (-0.772799, -1.345995, 1.127211, -1.701546, -1.525662, -0.602728) | (-0.530256, 0.323596, 0.602775) |

## 제외 후보와 최초 진단 기록

MULTI의 원본 목표 자세는 `upper_arm_link/0 / wrist_3_link/0` 자기 형상 쌍에서 기준 거리 19.786379 mm였다.
전체 최소 거리는 약 3 mm였다. 원본 목표 자세를 유지해야 하므로 MULTI는 승인 후보에서 제외했다.
BOX는 경유점에서 팔꿈치를 더 굽혔고, CYL은 경유점까지 어깨 회전을 늦춘 뒤 목표 방향으로 회전했다.

원본 시작·목표를 직접 연결한 진단 실행의 첫 표본과 마지막 표본을 비교했다.
모든 끝점의 최소 형상 쌍은 `floor / shoulder_link/0`이다.

| 장면 | 시작 최소 거리 (m) | 목표 최소 거리 (m) | 진단 기록 |
| --- | ---: | ---: | --- |
| [dev-obs-box-simple](../../benchmark/e01_v6/scenes/dev-obs-box-simple.yaml) | 0.0030000000000000304 | 0.0030000000000000027 | [samples.csv](../../runs/phase-8-kinematic/diagnostics/20261214T123351Z-ae1fe4/samples.csv) |
| [dev-obs-cyl-simple](../../benchmark/e01_v6/scenes/dev-obs-cyl-simple.yaml) | 0.002999999999999989 | 0.0030000000000000027 | [samples.csv](../../runs/phase-8-kinematic/diagnostics/20261214T123352Z-fe6d27/samples.csv) |
| [dev-obs-multi-simple](../../benchmark/e01_v6/scenes/dev-obs-multi-simple.yaml) | 0.0030000000000000304 | 0.0030000000000000027 | [samples.csv](../../runs/phase-8-kinematic/diagnostics/20261214T123353Z-73d433/samples.csv) |

UR5e의 shoulder 캡슐은 World Z축을 중심으로 회전하며 바닥에서 3 mm 위에 있다.
원본 모델의 치수로도 하단 높이는 `0.163 - 0.04 - 0.06 - 0.06 = 0.003 m`이다.
경유점을 바꿔도 모든 경로의 전체 최소 거리는 이 고정 거리 이하다.
[Core 기반 설계 R14](../001-core-foundation/research.md#r14-정량-기준-확정)에도 같은 거리와 적용 근거가 있다.

`runs/` 링크는 이 워크스페이스의 로컬 실행 기록을 가리킨다.

## T047 두 모드 통합 시험

승인된 6개 경로를 각각 같은 장면, 시작 자세와 시간표로 headless 실행했다.
기구학 재생은 모두 `VALID`였으며 기준 거리가 승인 기록과 일치했다.
물리 기반 실행은 모두 완료했고 금지 접촉 0건과 최종 관절 오차 `0.03 rad` 이내를 충족했다.

| 경로 ID | 기구학 판정 | 물리 판정 | 금지 접촉 | 최종 관절 오차 (rad) | 실행 기록 |
| --- | --- | --- | ---: | ---: | --- |
| `dev-free-long-complex-direct` | `VALID` | `PASS` | 0 | 0.016715809 | [기구학](../../runs/phase-8-t047.SipbTG/pytest/test_approved_benchmark_path_r0/records/20261214T125650Z-9915eb/summary.csv) · [물리](../../runs/phase-8-t047.SipbTG/pytest/test_approved_benchmark_path_r0/records/20261214T125651Z-493d59/summary.csv) |
| `dev-free-long-simple-direct` | `VALID` | `PASS` | 0 | 0.009164543 | [기구학](../../runs/phase-8-t047.SipbTG/pytest/test_approved_benchmark_path_r1/records/20261214T125654Z-953966/summary.csv) · [물리](../../runs/phase-8-t047.SipbTG/pytest/test_approved_benchmark_path_r1/records/20261214T125654Z-34be72/summary.csv) |
| `dev-free-short-complex-direct` | `VALID` | `PASS` | 0 | 0.007391277 | [기구학](../../runs/phase-8-t047.SipbTG/pytest/test_approved_benchmark_path_r2/records/20261214T125656Z-edac3b/summary.csv) · [물리](../../runs/phase-8-t047.SipbTG/pytest/test_approved_benchmark_path_r2/records/20261214T125656Z-8dd5f0/summary.csv) |
| `dev-free-short-simple-direct` | `VALID` | `PASS` | 0 | 0.009761546 | [기구학](../../runs/phase-8-t047.SipbTG/pytest/test_approved_benchmark_path_r3/records/20261214T125657Z-1f2e79/summary.csv) · [물리](../../runs/phase-8-t047.SipbTG/pytest/test_approved_benchmark_path_r3/records/20261214T125657Z-4f0d50/summary.csv) |
| `dev-obs-box-simple-via-1` | `VALID` | `PASS` | 0 | 0.011459788 | [기구학](../../runs/phase-8-t047.SipbTG/pytest/test_approved_benchmark_path_r4/records/20261214T125659Z-0f0a0c/summary.csv) · [물리](../../runs/phase-8-t047.SipbTG/pytest/test_approved_benchmark_path_r4/records/20261214T125700Z-73c680/summary.csv) |
| `dev-obs-cyl-simple-via-1` | `VALID` | `PASS` | 0 | 0.012225897 | [기구학](../../runs/phase-8-t047.SipbTG/pytest/test_approved_benchmark_path_r5/records/20261214T125702Z-004784/summary.csv) · [물리](../../runs/phase-8-t047.SipbTG/pytest/test_approved_benchmark_path_r5/records/20261214T125703Z-c86e31/summary.csv) |

[T047 시험 세션 요약](../../runs/phase-8-t047.SipbTG/session/20261214T125647Z-cd5827/summary.csv)
