# Research: Core 기반 및 검증 (core-foundation)

**Date**: 2026-12-13 | **Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

이 문서는 plan의 기술 결정과 근거를 모은다. 확인 사실은 2026-12-13에 motionlab 환경에서 원본 모델을
메모리 안에서만 합성해 읽기 전용으로 측정한 결과다. 원본 파일은 바꾸지 않았다.

## 확인한 환경과 모델 사실

| 항목 | 확인 값 |
| --- | --- |
| Python·패키지 | Python 3.14.8, MuJoCo 3.17.0, NumPy 2.4.6, SciPy 1.18.1, PyYAML 6.0.3, pytest 9.0.2, psutil 7.2.2 (`/home/seolj/miniforge3/envs/motionlab/bin/python`) |
| 설치가 필요한 패키지 | 없음. hypothesis, pydantic, jsonschema, pinocchio는 없으며 이 설계는 쓰지 않는다 |
| MuJoCo API | `mj_resetData`, `mj_resetDataKeyframe`, `mj_forward`, `mj_step`, `mj_kinematics`, `mj_jacSite`, `mj_jacBody`, `mj_inverse`, `mj_fullM`, `mj_contactForce`, `mj_geomDistance`, `mj_getState`/`mj_setState`, `MjSpec` 모두 있음 |
| 원본 물리 기본값 | timestep `0.002 s`, gravity `(0, 0, -9.81) m/s²`, integrator `implicitfast`, solver Newton, iterations 100, cone pyramidal (`third_party/menagerie/universal_robots_ur5e/ur5e.xml`, `scene.xml`) |
| 원본 구성 | `nq = nv = nu = 6`, keyframe 1개(`home`), TCP site `attachment_site`, base body는 world에 고정(관절 없음) |
| 원본 충돌 형상 | 바닥 plane 1개, 로봇 링크 충돌 형상 10개(capsule 9, wrist_3의 cylinder 1). base 링크에는 충돌 형상이 없다 |
| 베이스 원통 합성 결과(Home) | 베이스 원통–shoulder_link capsule이 `-0.0961 m`로 겹침, 베이스 원통–upper_arm_link 거리 `0.003899 m`, 베이스 원통–바닥 `≈0 m`(맞닿음). Home에서 다른 접촉은 없음 |
| 거리 계산 | `mj_geomDistance`가 sphere–plane, box–plane, box–sphere에서 해석해와 `1e-15 m` 수준으로 일치. 형상쌍 82개 전부를 상태 하나에서 계산하는 데 0.1 ms 미만 |

## R1. 패키지 배치와 실행 방법

- **Decision**: Core는 `core/motionlab_core/` 패키지로 둔다. 설치(pip install) 없이 저장소 루트의
  `pyproject.toml`에 있는 pytest `pythonpath` 설정과 `PYTHONPATH=core`로 실행한다.
- **Rationale**: 패키지 설치는 사용자가 직접 한다(AGENTS.md). 설치 단계가 없으면 환경 차이가 줄어든다.
  `docs/architecture.md §외부 의존성과 저장소 구조`의 `core/`·`tests/`·`configs/` 위치를 그대로 쓴다.
- **Alternatives considered**: editable 설치(사용자 설치 단계 필요), `core/` 자체를 패키지명으로 쓰기
  (`core`는 import 이름이 너무 일반적이라 다른 패키지와 충돌할 수 있음).

## R2. 모델 정본과 식별

- **Decision**: 원본 `scene.xml`을 `MjSpec`으로 읽어 메모리에서 장면을 합성한다. 모델 ID는
  `menagerie/universal_robots_ur5e@<Menagerie 커밋>+sha256:<ur5e.xml 앞 12자리>`이다. 커밋 값은
  `docs/architecture.md §구성요소 간 약속` 로봇 모델 정본을 코드 상수 한 곳에 출처와 함께 둔다.
  시험은 원본 자산 27개의 sha256 manifest를 시험 전후로 비교한다.
- **Rationale**: 원본 파일은 읽기 전용이다(`docs/requirements.md CON-002`). 내용 해시를 ID에 넣으면
  원본이 바뀐 경우를 바로 알 수 있다.
- **Alternatives considered**: 합성 결과를 MJCF 파일로 저장(원본과 사본이 함께 생겨 정본이 흐려짐).

## R3. 물리 설정과 조정 범위

- **Decision**: timestep·gravity·integrator·solver·접촉 기본값은 원본 모델 값을 그대로 쓰고, 이 기능에서는
  덮어쓰기 설정을 두지 않는다. 기록에는 실제 사용한 값을 남긴다.
- **Rationale**: 원본 물리·구동 특성 보존(`docs/requirements.md CON-002`, `docs/decisions.md DEC-001`).
  조정할 필요가 확인되면 그때 기능 설계로 추가한다.
- **Alternatives considered**: 실행 설정에서 timestep 덮어쓰기 허용(원본 보존 원칙과 충돌하고, 지금은 필요가 확인되지 않음).

## R4. 물리 접촉과 허용 접촉의 일치

- **Decision**: 합성 장면에 `base`–`shoulder_link` body 쌍의 접촉 제외를 추가한다. 다른 인접 링크 쌍은
  MuJoCo의 parent 필터가 이미 제외한다. 로봇과 바닥·정적 장애물의 비인접 접촉은 물리적으로 발생한다.
- **Rationale**: base가 world에 고정돼 있어 parent 필터가 base–shoulder 쌍에 적용되지 않는다. 베이스 원통이
  Home에서 shoulder capsule과 9.6 cm 겹치므로, 제외하지 않으면 물리 실행 내내 가짜 접촉력이 생긴다.
  이 쌍은 spec의 허용 접촉(인접 링크 쌍)이므로 기하 판정과 물리 접촉이 같은 정책을 따르게 된다.
  원본 모델에는 base 충돌 형상이 없어 원래 이 접촉이 없었으므로 원본 거동도 보존된다.
- **Alternatives considered**: 베이스 원통을 물리에서 빼고 기하 판정에만 사용(바닥 위 베이스의 물리 의미가 사라짐),
  원통 치수 조정(아키텍처 계약 값을 바꾸는 프로젝트 수준 변경).

## R5. 충돌·유효 판정 방식

- **Decision**: 판정 전용 `MjData`에 관절 위치를 넣고 `mj_kinematics`만 수행한 뒤, 정책상 판정 대상인
  모든 형상쌍에 `mj_geomDistance`를 호출한다. 형상쌍은 로봇 링크 충돌 형상과 (다른 로봇 링크, 베이스 원통, 바닥,
  정적 장애물)의 조합이며, 허용 접촉 세 가지는 대상에서 뺀다. 판정 규칙은 **거리 ≤ margin이면 무효**다.
- **Rationale**: 쌍 전체 계산이 상태당 0.1 ms 미만이라 broad phase 최적화가 필요 없고, 모든 쌍의 거리가 남아
  최소 거리 보고와 재현이 쉽다. "≤"를 쓰면 margin 0일 때 맞닿음(거리 0)도 무효가 되어 clarify 답
  ("0이면 실제 접촉·침투만 무효")과 일치한다. 살아 있는 시뮬레이션 상태를 건드리지 않는다.
- **Alternatives considered**: `mj_collision`의 접촉 목록에 geom margin을 주는 방식(parent 필터·contype에 묶여
  정책을 코드로 명시하기 어렵고 경계 규칙이 MuJoCo 내부 비교에 의존), 물리 step 중 접촉으로 판정(기하 판정과 물리 결과를 섞음, spec FR-022 위반).

## R6. 관절 구간 검사

- **Decision**: 두 관절 상태 사이를 관절 공간에서 선형 보간한다. 표본 수는 `n = max(1, ceil(max_j |Δq_j| / max_joint_step))`이고
  양 끝점을 포함한 `n + 1`개 표본을 순서대로 검사한다. 처음 무효인 표본에서 멈추고 그 위치를 보고한다.
  `n + 1`이 `max_samples`를 넘거나 거리 계산이 비유한 값을 내면 검사 미완료다. 길이 0인 구간은 표본 1개다.
  값은 [collision-policy 계약](contracts/collision-policy.md)의 설정 파일 한 곳에 둔다.
- **Rationale**: 경로 생성은 범위 밖이므로 가장 단순한 보간을 쓴다. 관절별 최대 이동량으로 표본 간격을 묶으면
  결과가 재현 가능하고 정책을 기록하기 쉽다. 연속 충돌 보장이 아니라 표본에 한정한 판정이다(`docs/requirements.md CON-003`).
- **Alternatives considered**: TCP 직선 보간(IK 필요, 범위 밖), 이분 탐색 순서(첫 충돌 위치 보고가 어려움), 연속 충돌 검사(비범위).

## R7. 시뮬레이션 수명주기와 연속 실행

- **Decision**: `Simulation`이 MjModel·MjData를 소유한다. 상태는 `PAUSED`(로드 직후 포함), `RUNNING`, `CLOSED`다.
  `run()`은 백그라운드 스레드에서 step을 반복하고 `pause()`는 그 스레드를 멈춘다. 모든 상태 변경과 조회는 lock 안에서
  하고, 조회 결과는 복사본이다. `step`·`reset`·관절 상태 적용·장면 전환·snapshot 복원은 `PAUSED`에서만 허용한다.
  reset은 `qpos`=장면 초기 관절 상태, `qvel`=0, `ctrl`=초기 관절 상태, 외력=0, `time`=0으로 만들고 `mj_forward`로 파생값을 갱신한다.
  snapshot은 `mj_getState`의 전체 물리 상태(`mjSTATE_INTEGRATION`)와 모델·장면 ID를 담는다.
  `close()`(컨텍스트 종료 포함)는 실행 스레드를 멈추고 MjModel·MjData 참조를 놓은 뒤 `CLOSED`로 바꾼다. 그 뒤에는
  `status`·`close()`만 허용하고 나머지는 `INVALID_STATE`다(spec SC-009, T058에서 사용자 결정, 동작표는 data-model §SimulationStatus).
- **Rationale**: spec의 실행·일시정지 시나리오를 GUI 없이 만족하면서, 3단계 Windows 연동이 같은 API를 그대로 쓸 수 있다.
  reset 때 `ctrl`을 초기 관절 상태로 두면 위치 액추에이터가 초기 자세를 유지한다(원본 Home keyframe의 `ctrl`과 같은 방식).
- **Alternatives considered**: 동기식 `run(n_steps)`만 제공(일시정지 시나리오를 만족하지 못함), asyncio(외부 호출자에게 이벤트 루프를 강요).

## R8. 진단 계산과 실행 상태의 분리

- **Decision**: FK·Jacobian·동역학·충돌 판정은 요청한 관절 상태를 넣은 별도 `MjData`에서 계산한다. 관절 상태를 주지
  않으면 현재 시뮬레이션 상태의 복사본으로 계산한다. 진단 계산은 시뮬레이션 시간과 상태를 바꾸지 않는다.
- **Rationale**: 진단과 실행이 섞이면 재현성이 깨진다(`docs/requirements.md NFR-004`, 헌법 IV).
- **Alternatives considered**: 살아 있는 `MjData`에서 계산 후 복원(스레드 실행 중 경쟁 상태 위험).

## R9. 계산 API의 프레임·부호·순서

- **Decision**: Pose는 World 프레임 XYZ[m]와 Quaternion `(w, x, y, z)`로 반환한다. Jacobian은 `6 × 6`이며 위 3행이
  선속도, 아래 3행이 각속도이고 둘 다 World 프레임 기준이다. 선속도 기준점은 대상 site·body 원점이다. 동역학의 힘·토크는
  관절 공간 `[N·m]` 6벡터이고, 질량 행렬은 `6 × 6`이다. 외력은 body의 COM에 World 프레임 `[Fx, Fy, Fz, Tx, Ty, Tz]`로 건다.
  접촉력은 World 프레임 힘 벡터와 접촉 형상쌍으로 보고한다. 부호는 MuJoCo 접촉 규약을 따른다: normal은 geom1 → geom2,
  힘은 geom1이 geom2에 가하는 힘이며 법선 성분이 양수면 밀어내는 힘이다(2026-12-13 바닥 위 구 사례로 확인, 법선력 = 무게). SciPy 회전과의 경계에서는 `(x, y, z, w)` 변환을 한 함수에서만 한다.
- **Rationale**: `docs/architecture.md §구성요소 간 약속`의 단위·프레임·자세 표현 규약을 따르며, MuJoCo의 내부 규약
  (Jacobian 행 분리, `xfrc_applied`의 COM 기준)과 맞춰 변환 오류를 줄인다.
- **Alternatives considered**: 각속도 먼저(일부 로봇 라이브러리 관례, MuJoCo와 달라 변환이 늘어남).

## R10. 데이터 계약과 정의 위치

- **Decision**: 공통 데이터 형식은 `core/motionlab_core/contracts.py`의 불변 dataclass와 enum에 한 번만 정의한다.
  문서 정본은 [data-model.md](data-model.md)이고, 2단계 이후 기능은 이 두 곳을 참조한다. 배열은 `float64`·읽기 전용이다.
- **Rationale**: `docs/architecture.md §위험과 미결정`의 상태·장면 데이터 형식 계약을 1단계에서 확정하고 정의 위치를 남겨야 한다.
  헌법 V(한 곳 정의).
- **Alternatives considered**: pydantic·jsonschema(설치 필요, 새 의존성), 딕셔너리(필드 검증과 정적 검사가 약함).

## R11. 장면·설정 파일 형식

- **Decision**: 장면 정의와 실행 설정은 YAML이다. 로더는 중복 키, 알 수 없는 키, 타입 불일치를 거절한다(PyYAML 기본 로더는
  중복 키를 조용히 덮어쓰므로 중복 키를 거절하는 로더를 쓴다). 장면 ID는 정규화한 장면 내용(JSON, 키 정렬, 실수 `repr`)의
  sha256 앞 12자리와 장면 이름의 조합이다. 베이스 원통의 형상 값은 `docs/architecture.md §구성요소 간 약속` 베이스 충돌 형상을
  코드 상수 한 곳에 출처와 함께 두고, 장면 파일은 `base_proxy: pose_base_proxy`로 그것을 가리킨다.
- **Rationale**: YAML 설정은 `docs/architecture.md C12`의 책임이다. 내용 기반 ID는 같은 정의에서 같은 ID를 보장한다(spec FR-004).
- **Alternatives considered**: MJCF 조각 파일(원본 형식과 섞여 검증이 어려움), 파일 경로를 ID로 사용(같은 내용이 다른 ID가 됨).

## R12. 실행 기록과 자원 측정

- **Decision**: 실행마다 `run_id`(UTC 시각+짧은 난수) 폴더에 `run.log`, `summary.csv`(1행), 설정으로 켠 경우
  `timeseries.csv`를 쓴다. 실행 시간은 `time.perf_counter()` 초, CPU는 프로세스 user+system 초(psutil), 메모리는
  최대 RSS MiB와 종료 시 RSS MiB를 기록한다. 시뮬레이션 시간은 별도 열이다. 출력 폴더는 설정에서 반드시 명시하고 기본값을 두지 않는다.
  성능 기준선은 `baseline/core-foundation/`에 저장한다. 기록을 쓰지 못하면 실행을 실패로 보고한다.
- **Rationale**: `docs/requirements.md NFR-002`, spec FR-026–FR-029, clarify 답(요약 항상, 시계열 선택). `baseline/`은
  `docs/architecture.md §외부 의존성과 저장소 구조`의 예약 위치다.
- **Alternatives considered**: 암묵 기본 출력 폴더(헌법 VI 위반), 별도 프로파일러(설치 필요).

## R13. 독립 기준값

- **Decision**:
  - FK: 시험 쪽에 MJCF XML을 직접 파싱하는 NumPy 기구학 연쇄를 따로 구현해 MuJoCo 결과와 비교한다. 관절각 0 자세는 손 계산 값과도 비교한다.
  - Jacobian: 같은 FK의 중앙 유한차분.
  - 좌표·자세 변환: SciPy `Rotation`과 손 계산 사례(90° 회전, 부호 반전 Quaternion, RPY 경계 ±π/2).
  - 동역학: 질량 행렬 대칭·양의 정부호, 역동역학 → 순동역학 왕복, 속도 0에서 bias force와 독립 FK로 구한 중력 토크(Σ J_com,iᵀ m_i g) 비교.
  - 형상 거리: 시험 쪽 해석해(sphere–sphere, sphere–plane, box–plane, box–sphere, capsule–sphere).
  - 접촉력: 보고한 World 접촉력을 접촉점 Jacobian으로 관절 공간에 옮긴 합 Σ Jᵀf가 물리 제약력과 일치하는지(평형 여부와 무관한 관계), 법선력이 양수인지 확인.
  - 액추에이터 응답: 목표 변경 후 관절 오차 감소율.
- **Rationale**: 헌법 III — 기대값은 검증 대상 코드와 독립된 출처에서 얻는다.
- **Alternatives considered**: pinocchio 비교(설치 필요), MuJoCo 출력 저장 후 회귀 비교(독립 기준값이 아님).

## R14. 정량 기준 (확정)

`docs/requirements.md §미결정` 정량 수용 기준에 따라 아래 값을 2026-12-13 사용자 승인으로 확정했다. 허용차를 넓히려면 헌법 III에 따라 사용자 승인과 근거 기록이 필요하다.
값은 설정 파일 한 곳(`configs/validation/tolerances.yaml`, `configs/collision/default.yaml`)에 둔다.

| 항목 | 확정 값 | 근거 |
| --- | --- | --- |
| FK 위치·방향 허용차 | `1e-9 m`, `1e-9 rad` | 두 구현 모두 float64 같은 수식 |
| Jacobian 대 중앙 유한차분 | 절대 `1e-6` (h = `1e-6 rad`) | 차분 절단 오차 O(h²) |
| 단위·자세 왕복, SciPy 대조 | `1e-12` | 부동소수 반올림 수준 |
| 역동역학 → 순동역학 가속도 | `1e-8 rad/s²` | 제약 없는 상태에서 정확 관계 |
| 중력 토크 대 독립 계산 | `1e-9 N·m` | 같은 질량·COM 데이터 |
| 형상 거리 대 해석해 | `1e-6 m` | 볼록 형상 거리 계산 허용 오차 수준 |
| 결정성(같은 설정 두 번 실행) | 완전 일치 | 단일 스레드 결정적 적분 |
| 시험 반복 수 | 사례당 1회, 결정성 시험만 2회 | 결정적 계산 |
| 액추에이터 응답 | Home에서 shoulder_pan 목표 `+0.2 rad`, `1.0 s`(500 step) 뒤 관절 오차 `< 처음 오차의 50%` (2026-12-13 사용자 승인) | spec 시나리오 "목표 쪽으로 움직인다"의 판정 기준. 원본 위치 액추에이터의 응답 확인 |
| 접촉력 일관성 | `\|Σ Jᵀf − 물리 제약력\| ≤ 1e-6 N·m`(관절별 절대), 법선력 `> 0` (2026-12-13 사용자 승인) | 보고한 World 접촉력의 프레임·부호 변환 검증. 정지 평형은 요구하지 않음 |
| margin 기본값 | `0.002 m` (2026-12-13 사용자 선택) | Home의 최소 거리 쌍인 바닥–shoulder_link `3.000 mm`(shoulder_link 캡슐 아래 끝, 어느 자세에서나 같음)보다 작아 Home이 유효(여유 약 1.0 mm). 다음으로 가까운 베이스 원통–upper_arm은 `3.899 mm` |
| 구간 최대 관절 이동량 `max_joint_step` | `0.005 rad` (2026-12-13 사용자 선택) | 표본당 TCP 이동 약 4.5 mm 이하, π rad 구간도 약 630표본 |
| 구간 최대 표본 수 `max_samples` | `10000` (제안표 승인) | 넘으면 검사 미완료. `max_joint_step`과 함께 약 50 rad 이동까지 검사 |
| 최소 거리 보고 상한 `distance_report_max` | `1.0 m` (제안표 승인) | 작업 공간 규모. 이보다 먼 거리는 상한값으로 보고 |
