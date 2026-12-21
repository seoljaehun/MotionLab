# Benchmark 제작·카탈로그 시험 자산 (specs/005-benchmark-case-generation)

## `catalogs/` — 시험 카탈로그 (T007)

`build_catalogs.py`가 만든다. 직접 고치지 않고 스크립트를 고쳐 다시 만든다.

```bash
PYTHONPATH=core /home/seolj/miniforge3/envs/motionlab/bin/python tests/fixtures/benchmark-gen/build_catalogs.py
```

형식은 `specs/005-benchmark-case-generation/contracts/catalog-format.md`다. 카탈로그 파일 옆의 `scenes/`·`cases/`만 참조할 수
있다(spec FR-024). 유형 정의는 공식 `benchmark/types.yaml`을 그대로 가리킨다.

### 장면과 경로

Home은 `ur5e.xml` keyframe `home`, Home TCP는 World `(-0.134, 0.492, 0.488)` m다(`tests/fixtures/paths/README.md`).

- `scenes/open-space-home.yaml`: 장애물 없음, 초기 자세 Home.
- `scenes/single-obstacle-arc-box.yaml`: 반변 0.05 m 상자 하나. 중심은 Home TCP를 World z축(shoulder_pan 축)으로 0.6 rad 돌린
  위치다. pan만 +1.0 rad 이상 도는 직접 연결은 pan +0.6 rad 부근에서 손목이 상자를 지나므로 막힌다. 참조 경로는 shoulder_lift를
  −1.9(또는 −2.2) rad로 젖혀 TCP를 올리고 당긴 뒤 돌고, 다시 내린다.

| 사례 | 목록 | 참조 경로 | 직접 연결 |
| --- | --- | --- | --- |
| `open-space/pan-left` | 공식 | Home → pan +0.5 | `VALID` |
| `open-space/wrist-turn` | 공식 | Home → pan −0.4, wrist_1 −0.3, wrist_3 +0.5 | `VALID` |
| `single-obstacle/arc-detour` | 공식 | Home → lift −1.9 → pan +1.2 → lift Home | `BLOCKED` |
| `single-obstacle/arc-detour-high` | 공식 | Home → lift −2.2 → pan +1.0 → lift Home | `BLOCKED` |
| `single-obstacle/arc-review` | 검토(`pending`) | Home → lift −1.9 → pan +1.4 → lift Home | `BLOCKED` |

스크립트가 Core로 구하는 값은 식별자와 정의값뿐이다: 장면 ID, 파일 SHA-256, 목표 TCP Pose(정의상 FK(`reference_goal_q`)), 기존 규칙
(`constant_joint_speed` 0.5 rad/s, 최소 0.1 s)의 `times`. 참조 경로의 각 구간이 Core 구간 검사 `VALID`이고 직접 연결의 판정이 위 표와
같은지는 만들 때 확인만 한다(시험 자산의 전제이며, 시험의 기대값이 아니다). `validation.yaml`은 자리 표시 기록이고, `approval.yaml`의
결정 원문은 "시험 카탈로그 자산(사용자 결정 아님)"이다.

### 카탈로그 파일

| 파일 | 내용 | 기대 |
| --- | --- | --- |
| `catalog.yaml` | 공식 사례 4개(유형 2개) | 오류 없음 |
| `review.yaml` | 검토 후보 1개 | 오류 없음. 함께 읽으면 `single-obstacle` 사례 3개 |
| `review-only.yaml` | 공식 사례 없음 | 검토 목록과 함께 읽으면 후보 1개만 |
| `err-*.yaml`(항목) | 첫 항목 하나만 잘못됨, 둘째 항목(`open-space/wrist-turn`)은 정상 | 기대 code·필드는 `tests/unit/test_benchmark_catalog.py` 표 |
| `err-file-*.yaml` | 파일 전체 오류(중복 키, 알 수 없는 키, 형식 이름, 유형 파일 없음) | 오류 항목 하나 |
| `review-err-*.yaml` | 검토 목록의 `approved` 항목, 공식 목록과 겹치는 사례 | 해당 항목 오류 |
| `windows-errors.yaml` | 정상 2개(`open-space/pan-left`, `single-obstacle/arc-detour`)와 오류 4개(`open-space/err-missing` 없는 파일, `err-scene-id` 장면 ID, `err-sha` 해시, `err-policy` 충돌 정책 해시) | Windows 시험 `tests/windows/win_benchmark.py`가 `tests/windows/service-errors.yaml`로 읽음 |
| `experiment/validation.yaml` | `scenes/`·`cases/` 밖 파일 | `err-ref-experiment`·`err-ref-dotdot`의 참조 대상(파일은 있으나 위치 때문에 거부) |

밖을 가리키는 심볼릭 링크는 Git·Windows 공유에서 다루기 어려워 시험이 임시 폴더에 복사해 만든다.

해시는 원본 모델(`ur5e.xml`)·`configs/collision/default.yaml`·`configs/validation/tolerances.yaml`에 묶여 있다. 이 파일들이 바뀌면
`identity` 불일치로 모든 항목이 오류가 되므로 스크립트를 다시 실행한다.

## `scenes/`·`candidates/` — 제작 도구 해석 기준 장면과 후보 (T019)

제작 도구(`benchmark/motionlab_casegen`) 시험의 입력이다. 기대 판정·위반 범주·첫 위반 위치는 아래처럼 형상 치수에서 손으로 정했고,
만들 때 Core로 같은지 확인만 했다(시험 자산의 전제). Core가 낸 값을 기대값으로 옮겨 적지 않는다(헌법 III).

공통 치수(`ur5e.xml`, `tests/fixtures/paths/README.md`): Home = `[-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0]` rad, Home TCP =
World `(-0.134, 0.492, 0.488)` m, 수직축까지 반경 `R = √(0.134² + 0.492²) = 0.510` m. shoulder_pan 축은 World z축이라 pan만 돌면
로봇 전체가 Home 자세 그대로 강체 회전한다. 어깨 높이 0.163 m, upper arm 0.425 m, forearm 0.392 m. 손목 링크 반경은 약 0.04 m다.

### 장면과 관절 구간

| 이름 | 장면 | 구간 `q(t) = q0 + t·(q1 − q0)` | 기대 직접 판정 | 위반 범주 | 첫 위반 `t` |
| --- | --- | --- | --- | --- | --- |
| 빈 공간 | `empty.yaml` | Home → Home + pan 0.5 | `VALID` | — | — |
| 1축 상자 | `blocking-box.yaml` | Home → Home + pan 1.2 | `BLOCKED` | `obstacle`만 | 0.25–0.45 |
| 얇은 판 | `thin-plate.yaml` | Home − pan 0.6 → Home + pan 0.6 | 아래 §얇은 판 | `obstacle` | 0.5(Home) |
| 바닥 근접 | `empty.yaml` | `FLOOR_SWEEP_START` → `FLOOR_SWEEP_GOAL` | `BLOCKED` | `floor`만 | 0 < t < 0.5 |
| self 자세 쌍 | `empty.yaml` | `SELF_SWEEP_START` → `SELF_SWEEP_GOAL` | `BLOCKED` | `self`만 | 0 < t < 0.5 |
| 섞인 범주 | `mixed-probe.yaml` | 바닥 근접과 같은 구간 | `BLOCKED` | `obstacle` 먼저, 뒤에 `floor` | 첫 위반은 `obstacle` |

- **빈 공간**: 강체 회전이라 모든 표본의 거리가 Home과 같다. Home은 유효하고 고정 쌍을 뺀 최소 거리(베이스 원통–upper arm 두 번째
  형상)가 0.02 m보다 크다(`tests/unit/test_benchmark_clearance.py`와 001 R14의 Home 형상 배치).
- **1축 상자**: 상자 중심은 `Rz(0.6)·(Home TCP)` = `(-0.3884, 0.3304, 0.488)`, 반변 0.05 m. Home TCP는 pan 0.6 rad(호 길이
  0.306 m) 떨어져 있어 시작·끝(pan 0, 1.2)은 상자에서 멀다. pan 오프셋 `φ`에서 TCP와 상자 중심의 호 거리는 `R·|φ − 0.6|`다. 손목이
  상자에 margin(2 mm) 안으로 들어오는 것은 호 거리가 `0.05 + 0.04 + 0.002 ≈ 0.092` m(상자 면 + 손목 반경)에서 `0.05·√2 + 0.04 +
  0.002 ≈ 0.113` m(상자 모서리 쪽) 사이일 때 처음 생기므로 `φ ∈ [0.6 − 0.23, 0.6 − 0.18] ≈ [0.37, 0.42]`, `t = φ / 1.2 ∈ [0.31,
  0.35]`다. 손목 위아래 링크의 반경 차를 생각해 시험 범위를 0.25–0.45로 넓게 잡는다. 장애물 말고 다른 쌍은 Home 강체 회전이라 위반이 없다.
- **얇은 판**: `tests/fixtures/scenes/collision_thin_wall.yaml`과 같은 기하(두께 5 mm, Home의 forearm 캡슐 위). pan 오프셋 `φ`에서
  판 중심은 forearm 축에서 접선 방향으로 `0.25·sin φ` 떨어진다. `φ = ±0.2`이면 0.0497 m이고 forearm 반경 0.038 m와 판 반두께 0.0025 m를
  빼도 약 9 mm가 남아 margin(2 mm) 밖이다. `φ = ±0.4, ±0.6`은 더 멀다. 따라서 관절 간격 0.4 rad(표본 pan −0.6, −0.2, 0.2, 0.6)의
  Core 구간 검사는 `VALID`이고, 그 절반 0.2 rad의 조밀 검증은 pan 0(Home) 표본에서 판에 걸려 거부한다. 기본 정책(0.005 rad)으로는 이런
  판을 손으로 설계하기 어려워, 시험은 같은 정책 형식에 `max_joint_step_rad = 0.4`만 바꾼 정책을 주입한다(조밀 간격 = 정책 간격/2).
- **바닥 근접**: `FLOOR_SWEEP_*` = `[-1.5708, -0.6, 1.567, W, -1.5708, 0]`, `W = -3.3 → 0.8`. upper arm이 수평에서 0.6 rad 위로,
  forearm이 수평 아래 0.967 rad(`L + E`)로 내려가 wrist_1 관절이 바닥 위 `0.163 + 0.425·sin 0.6 − 0.392·sin 0.967 ≈ 0.080` m에 온다.
  wrist_1만 돌리면 손목(wrist_2·wrist_3, 축에서 약 0.1 m + 반경 0.04 m)이 이 축 둘레 원을 그리며, 아래쪽을 지나는 동안 바닥에 0.08 m보다
  깊이 들어간다. 두 끝(W = −3.3, 0.8)은 손목이 축 위쪽에 있어 바닥에서 떨어져 있다. 위반은 손목이 아래 반원을 지나는 구간에서만 생기고,
  시작 W = −3.3에서 아래 반원 입구까지의 회전이 전체 4.1 rad의 절반보다 짧으므로 첫 위반 `t`는 0과 0.5 사이다. 로봇 링크끼리는 이 자세
  계열에서 손목이 forearm 반대쪽으로 돌아 만나지 않는다.
- **self 자세 쌍**: `SELF_SWEEP_*` = `[-1.57, -0.49, -0.56, 1.12, w2, 0]`, `w2 = -3.8 → -1.8`. 기존 self 위반 자세
  `SELF_Q`(`tests/integration/_collision_cases.py`, w2 = −2.7: forearm–wrist_2·wrist_3만 겹침)를 가운데 두고 wrist_2를 양쪽으로
  약 ±1 rad 돌린 두 끝이다. wrist_2가 돌면 wrist_3가 forearm 쪽으로 접혔다가 다시 펴진다. 끝점에서는 wrist_3가 forearm에서 떨어져 있고,
  가운데(SELF_Q 근처)에서만 self 쌍이 겹친다. 시작 −3.8에서 −2.7까지가 전체 2.0 rad의 절반을 조금 넘으므로 겹침이 시작하는 첫 위반은
  `t < 0.5`다. 바닥·베이스 원통은 forearm이 위로 선 이 자세에서 멀다.
- **섞인 범주**: 바닥 근접 구간 앞부분의 TCP 위치(W ≈ −3.1, `(-0.134, 0.711, 0.049)`)에 반지름 10 mm 구를 둔다. 시작 W = −3.3에서
  TCP는 0.028 m 위에 있어 떨어져 있고, 손목이 구를 지난 뒤 바닥 구간에 들어가므로 직접 연결 전 구간의 범주 집합은
  `{obstacle, floor}`, 첫 위반은 `obstacle`이다.

### 후보 (`candidates/<type_id>/<case_id>/candidate.yaml`)

| 후보 | 장면 | 구간 | 기대 직접 판정 | 쓰는 시험 |
| --- | --- | --- | --- | --- |
| `open-space/pan-left` | `open-space-pan-left.yaml`(빈 공간, 시작 Home) | Home → pan +0.5 | `VALID` | `test_casegen_cli.py`, `test_casegen_records.py` |
| `single-obstacle/arc-box` | `single-obstacle-arc-box.yaml`(1축 상자, 시작 Home) | Home → pan +1.2 | `BLOCKED`(`obstacle`) | `test_casegen_cli.py`, `test_casegen_planning.py` |

명령이 후보 폴더에 작업 기록을 쓰므로 시험은 `candidates/`와 `scenes/`를 같은 배치로 임시 폴더에 복사해 쓴다.
`arc-box`는 손목을 들어 상자 위로 넘기면 피할 수 있다(`catalogs/`의 `single-obstacle/arc-detour` 참조 경로가 그런 우회다). 탐색 시험은
정확해가 있다는 이 사실만 쓰고, 경로 모양은 기대하지 않는다.
