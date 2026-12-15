# Research: Windows 연동 및 완료 검증 (windows-integration)

**Date**: 2026-12-15 | **Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

계획 단계에서 정할 항목(spec Assumptions, `docs/architecture.md §위험과 미결정` Ubuntu–Windows 통신)의 결정과 근거다.

## R1. 실환경 사전 측정 (2026-12-15)

저장소 밖 임시 스크립트로 잰 값이다. 설계의 근거로만 쓰고, 합격 증거로 쓰지 않는다. 합격은 tasks의 실환경 확인과 최종 시험에서 판정한다.

| 항목 | 결과 |
| --- | --- |
| 실행 환경 | Windows 11, Python 3.14.8, MuJoCo 3.17.0, NumPy 2.4.6, PySide6 6.12.0, PyOpenGL 3.1.10. Ubuntu 쪽 MuJoCo·NumPy 버전과 같다. Windows venv에 PyYAML·psutil·SciPy·pytest는 없다 |
| WSL 네트워크 | NAT 모드. Ubuntu에서 `127.0.0.1`에만 연 포트에 Windows가 `127.0.0.1`로 연결됨 |
| 왕복 시간 | 200바이트 왕복 p50 0.24 ms, p99 0.68 ms |
| 저장소 접근 | Windows Python이 `\\wsl.localhost\Ubuntu-24.04\...`의 스크립트를 실행함. MuJoCo가 UNC 경로의 `scene.xml`을 직접 여는 것은 **실패**(`ParseXML: Error opening file`) |
| 컴파일한 모델(MJB) | 36.5 MB, 같은 장면이면 바이트가 같음. 전송 0.36 s, Windows 메모리 로딩 0.16 s, 로봇 형상·TCP 위치 차이 0.0 m |
| 장면 합성(Core) | 프로세스에서 처음 0.73–0.83 s, 이후 0.08–0.11 s(MuJoCo 자산 캐시) |
| OpenGL | Qt 호환 프로필 컨텍스트에서 MuJoCo 오프스크린 렌더링 성공(Intel UHD, OpenGL 4.6). 렌더링 컨텍스트 생성 0.45 s. 보이는 창은 아직 시험하지 않음 |
| 렌더링 시간 p50 / p95 | 기본값(그림자·반사 켬) 1280×720 100 / 197 ms. 그림자·반사 끔 20 / 54 ms, MSAA도 끔 18 / 28 ms |
| 단일 상태 충돌 판정 | p50 1.0 ms, p99 1.6 ms |
| 1배속 물리 실행 | 초당 28회 상태 계산·직렬화와 함께 실행해 실제 시간/시뮬레이션 시간 1.001–1.002, 순간 최대 지연 153 ms, 판정 `PASS` |

**설계에 준 영향**

- 기본 렌더링 설정은 초당 약 10회라 spec FR-013의 초당 20회를 못 맞춘다 → R7에서 그림자·반사를 기본으로 끈다.
- 전체 모델을 장애물 편집마다 보내면(합성 0.1 + 전송 0.36 + 로딩 0.16 + 컨텍스트 0.45 s) spec FR-013의 0.5초를 넘는다 → R4에서 모델은 연결마다 최대 한 번만 보낸다.

## R2. 통신 방식

- **Decision**: 로컬 TCP. Core가 `127.0.0.1`의 설정한 포트에서 기다리고 Windows 앱이 연결한다. 메시지는 길이 접두 프레임(JSON 머리 + 선택적
  이진 본문)이다. 형식은 [contracts/protocol.md](contracts/protocol.md)가 정본이다. Core는 표준 라이브러리 `socket`, Windows는 이미 쓰는
  PySide6의 `QTcpSocket`을 쓴다.
- **Rationale**: R1에서 NAT 모드의 `127.0.0.1` 연결이 확인됐다. `127.0.0.1`에만 열면 다른 컴퓨터의 연결이 들어오지 않는다(spec FR-006).
  `QTcpSocket`은 화면 이벤트 루프에서 동작해 통신용 스레드가 필요 없다. 새 의존성이 없다. JSON의 실수는 Python `repr`로 쓰여 `float64`가
  그대로 복원된다(spec SC-002).
- **Alternatives considered**:
  - WebSocket(`websockets` 17.4가 양쪽에 설치돼 있음) — 프레임과 ping이 이미 있지만, `docs/architecture.md §외부 의존성과 저장소 구조`에 없는
    의존성이고 양쪽에 비동기 루프가 필요하다. 단일 로컬 연결에는 이득이 작다. 기각.
  - 공유 파일(`\\wsl.localhost`) — 단절 감지와 순서 보장이 어렵다. 기각.
  - Windows가 서버 — NAT 모드에서 WSL이 Windows에 연결하려면 호스트 주소와 방화벽 설정이 필요하다. 기각.

## R3. 통신 계약의 정의 위치

- **Decision**: 프레임, 메시지 이름, 프로토콜 버전, 통신 오류 code, 화면 단위 계수는 새 패키지 `core/motionlab_protocol/`에만 정의하고 양쪽이 import한다.
  표준 라이브러리만 쓴다. 문서 정본은 [contracts/protocol.md](contracts/protocol.md)다. 1·2단계 데이터는 필드 이름과 enum 값을 바꾸지 않고
  싣는다(`specs/001-core-foundation/data-model.md`, `specs/002-benchmark-path-execution/data-model.md`).
- **Rationale**: Windows venv에는 PyYAML이 없어 `motionlab_core`를 import할 수 없다. 별도 패키지면 Windows에 추가 설치 없이 같은 정의를 쓴다(헌법 V).
  `core/` 아래에 두어 저장소 상위 구조를 바꾸지 않는다. 화면 단위 계수는 지금 `motionlab_core.transforms`에 있으므로 새 패키지로 옮기고
  `transforms`가 가져다 쓴다. 함수 이름과 결과는 그대로다.
- **Alternatives considered**: Windows에 PyYAML·psutil 설치 — 사용자가 설치해야 하고 화면 앱이 Core 전체에 의존한다. 기각.
  양쪽에 같은 상수를 따로 정의 — 헌법 V 위반. 기각.

## R4. Windows 모델 로딩과 장면 표시

- **Decision**: Core가 장애물 없는 장면(로봇 + 바닥 + 베이스 원통)을 1단계 합성 코드로 컴파일한 **기본 모델**(MJB)을 보낸다. Windows는 메모리에서
  읽어 쓰고 파일로 저장하지 않는다. 장애물은 모델에 넣지 않고, Core가 보낸 장면 정의를 화면용 형상으로 그린다. 앱은 받은 기본 모델의
  SHA-256을 기억해, 같은 실행 중 다시 연결할 때 값이 같으면 다시 받지 않는다.
- **Rationale**: 합성 규칙(베이스 원통 부착 등)이 Core 한 곳에만 있다. MuJoCo가 UNC 경로를 직접 못 여는 문제(R1)를 피한다. 장면 전환과
  장애물 편집이 작은 메시지로 끝나 0.5초 기준에 여유가 있다. 장애물은 세 가지 기본 형상뿐이라 크기 의미가 장면 계약과 같다.
- **조건**: MJB는 MuJoCo 버전이 같아야 읽힌다. 연결 확인에서 양쪽 MuJoCo 버전이 다르면 `MODEL_MISMATCH`로 거절한다.
- **일치 확인**: 앱은 (1) 모델 ID와 기본 모델 SHA-256, (2) 상태의 장면 ID와 마지막으로 받은 `scene`의 장면 ID, (3) 같은 관절각에서 화면 모델의 TCP와 Core TCP의
  차이를 확인한다. (3)이 R10 허용차를 넘으면 모델 불일치로 표시한다. 이것은 표시 검사이며 충돌·합격 판정이 아니다(spec FR-002).
- **Alternatives considered**:
  - Windows가 UNC로 파일을 바이트로 읽어 VFS로 MuJoCo에 전달 — 가능하지만 장면 합성 코드를 Windows에 한 벌 더 두어야 한다. 기각.
  - 장면마다 전체 MJB 전송 — 0.5초 기준 초과(R1). 기각.

## R5. Core 쪽 구조 (`C11`)

- **Decision**: `core/motionlab_core/service/`에 목록(`catalog`), 세션(`session`), 실행 기록(`runs`), 서버(`server`), CLI를 둔다. 세션이 `Simulation`
  하나를 소유하고 모든 명령을 순서대로 하나씩 처리한다. 스레드는 연결 수락(주 스레드), 수신·명령 처리, 상태 전송, 경로 실행(2단계의 기존
  작업 스레드), 실행 종료 처리다.
- **Rationale**: 1·2단계 API가 동기·스레드 방식이라 비동기 루프보다 잘 맞는다. 상태 전송은 이전 전송이 끝난 뒤 **최신 상태만** 만들어 보내므로,
  화면이 느려도 대기열이 쌓이지 않고 실행 스레드를 막지 않는다(spec FR-013).
- **의존 방향**: `service`는 GUI·렌더링에 의존하지 않는다(헌법 IV). Benchmark 자산은 설정에 적힌 경우에만 파일로 읽고 `motionlab_benchmark`를
  import하지 않는다(`docs/requirements.md FR-001`, 002 research R15).

## R6. 1배속 진행과 일관된 상태 관찰 (Core에 더하는 API)

- **Decision**: `Simulation.new_execution`에 선택 인자 `realtime_factor: float | None = None`을, `PathExecution`에 `observation()`을 더한다.
  `None`이면 지금과 똑같이 최대 속도다. 값이 있으면 tick을 마친 뒤 목표 시각까지 기다린다. 목표 시각은 기구학적 재생은 표본의 경로 시간,
  물리 기반 실행은 step 수 × timestep으로 정한다. 늦으면 기다리지 않고 따라잡는다. 일시정지한 시간은 목표 시각에서 뺀다. 기다리는 중에도
  일시정지·중단을 바로 처리한다. `observation()`은 마지막으로 끝난 tick의 값을 한 묶음으로 돌려준다(data-model §ExecutionObservation).
- **Rationale**: tick의 순서와 계산을 건드리지 않으므로 판정과 기록 상태가 같다(spec FR-021, FR-024). `Simulation.run(realtime_factor)`와 이름과
  뜻이 같다. 여러 조회를 따로 부르면 tick 사이에 값이 섞일 수 있어, 같은 시점의 값 묶음이 필요하다(spec FR-009).
- **Alternatives considered**: `on_tick`에서 기다리기 — 기구학 표본의 경로 시간을 알 수 없고, 기다리는 동안 일시정지가 늦어진다. 2단계 계약이
  시험용으로 정한 지점이기도 하다. 기각.

### 실행 시작 시각

- **Decision**: 서비스의 `start`는 물리 기반 실행이면 시뮬레이션을 초기화(`reset`)한 뒤 시작한다. 초기화 전 상태를 `snapshot()`으로 보관하고, 시작이
  거절되거나 기록을 열지 못하면 `restore()`로 되돌린다. 중간 상태는 밖으로 보내지 않는다. 기구학적 재생은 초기화하지 않아 시뮬레이션 시간이
  바뀌지 않는다(spec US3 시나리오 1).
- **Rationale**: 한 `Simulation`에서 물리 실행을 이어서 시작하면 관절 상태는 완전히 같지만 기록의 시뮬레이션 시간이 앞 실행만큼 밀린다(2026-12-15 실측
  3.558 s). GUI 없는 실행은 항상 0에서 시작하므로 spec FR-024를 지키려면 시작 시각을 맞춰야 한다. `restore()` 뒤의 관절 상태와 시간은 원래와
  같고, 기구학적 재생은 물리 실행 뒤에 해도 표본이 완전히 같음을 확인했다.
- **비교 대상**: 물리 기반 실행은 판정과 `timeseries.csv`·`contacts.csv` 전체, 기구학적 재생은 판정과 `samples.csv` 전체다. 기구학적 재생의 `sim_time_end_s`는
  시작 시각이므로 비교하지 않는다.

## R7. Windows 앱 구조와 렌더링

- **Decision**: `visualization/motionlab_viewer/`에 (1) Qt 없는 부분(연결 상태기계, 메시지 해석, 화면용 값 변환)과 (2) Qt·OpenGL 부분을 나눈다.
  3차원 화면은 `QOpenGLWindow`를 창 컨테이너로 넣고 MuJoCo 렌더러로 그린다. 기본 화면 설정은 **그림자 끔, 바닥 반사 끔, MSAA 2배**이며
  `configs/visualization/default.toml`에 둔다(Windows Python의 표준 `tomllib`로 읽음). 화면은 새 상태나 카메라 변경이 있을 때만 다시 그린다.
- **Rationale**: Qt 없는 부분은 Ubuntu에서 시험할 수 있다(헌법 III). `QOpenGLWindow`는 창의 기본 프레임버퍼에 직접 그려 MuJoCo의 창 렌더링
  방식과 맞는다. R1에서 그림자·반사를 끄면 p50 20 ms다.
- **화면 배율**: 3차원 화면의 그리기 크기는 창 크기에 Qt의 화면 배율을 곱해 정한다. 글꼴은 Windows 기본 글꼴을 쓴다.
- **위험과 대안**: 보이는 창에서의 동작은 tasks의 첫 실환경 확인에서 본다. `QOpenGLWindow`가 맞지 않으면 MuJoCo 오프스크린 버퍼에 그린 뒤
  `QOpenGLWidget`으로 옮긴다(오프스크린은 R1에서 동작함). MX250 GPU가 있지만 선택은 Windows 설정에 달려 있어 설계가 기대지 않는다.
- **T005 실측**: OpenGL 2.1과 호환 함수를 요청한 `QOpenGLWindow`가 Intel UHD에서 OpenGL 4.6 컨텍스트로 평균 47.54 Hz를 기록했다.
  초기 OpenGL 3.3 프로필에서의 기본 창 오류 및 오프스크린 시도 결과도 [실환경 기록](validation/windows-environment.md)에 남겼다.

## R8. 단절 감지, 재연결, 중복 처리

- **Decision**:
  - 양쪽은 보낼 것이 없어도 `heartbeat_s`마다 `ping`을 보내고, `timeout_s` 동안 아무것도 받지 못하면 끊긴 것으로 본다. TCP 종료·오류는 바로
    단절이다. 두 값은 Core 설정 한 곳에 두고 연결 확인 때 앱에 알려 준다.
  - 앱은 `retry_interval_s`마다 다시 연결한다. 통신 형식·모델 불일치나 사용 중 거절이면 자동 재시도를 멈춘다.
  - 앱은 실행할 때 만든 `client_id`를 보낸다. 같은 `client_id`가 다시 연결하면 Core는 남아 있는 이전 연결을 끊고 새 연결을 받는다. 다른
    `client_id`면 Core가 기존 연결에 `ping`을 보내 확인한다. 기존 앱이 무엇이든 보내면 새 연결을 `BUSY`로 거절하고, `timeout_s` 동안 아무것도 오지 않으면
    기존 연결을 끊고 새 연결을 받는다. 확인하는 동안 새 연결에도 `ping`을 보낸다.
  - 한 번의 전송이 `timeout_s` 안에 끝나지 않아도 단절로 본다. 받기를 멈춘 앱이 연결을 계속 차지하지 않게 한다.
  - 명령 ID는 연결마다 1부터 늘어나는 정수다. 이미 처리한 ID가 다시 오면 적용하지 않고 이전 응답을 돌려준다.
  - 단절 때 응답을 받지 못한 명령은 "결과 미확인"으로 표시하고 다시 보내지 않는다. 다시 연결한 뒤 받은 Core 상태가 결과다(spec FR-028).
- **Rationale**: 한쪽만 먼저 단절을 알아차린 상황에서 자기 자신의 옛 연결 때문에 `BUSY`가 되면 자동 재연결이 멈춘다. `client_id`가 이것을 막으면서
  두 번째 앱 거절(spec FR-006)도 지킨다. 비정상 종료한 앱을
  다시 열면 `client_id`가 바뀌므로 Core가 기존 연결의 생존을 확인해야 한다. 앱이 `BUSY` 뒤에 재시도하는 방식은 spec FR-028(사용 중 거절은 자동으로
  되풀이하지 않음)에 어긋나 쓰지 않는다. 살아 있는 앱은 `heartbeat_s` 안에 응답하므로 `BUSY` 거절도 빠르다.

## R9. 장애물 편집과 연속 조작

- **Decision**: 편집 명령은 바꿀 장애물 이름, 새 위치·방향·크기, 편집 기준 장면 ID를 담는다. Core는 현재 장면 ID와 다르면
  `MODEL_SCENE_MISMATCH`로 거절한다. 맞으면 바뀐 정의로 `switch_scene`을 한 뒤 편집 전 관절각을 속도 0으로 다시 적용한다. 두 단계 사이의
  상태는 밖으로 보내지 않는다. 새 `scene`을 응답보다 먼저 보내 다음 편집이 항상 새 장면 ID를 쓰게 한다. 장면 이름은 그대로이고 ID의 해시만 바뀐다.
- 방향은 RPY(고정축 X→Y→Z)로 보내고 Quaternion 변환은 Core의 `transforms`가 한다. Windows에는 회전 변환 코드를 두지 않는다.
- 슬라이더처럼 연속으로 바뀌는 조작은 앱이 응답을 받은 뒤 **가장 최근 값 하나만** 보낸다. 중간 값은 건너뛰어도 마지막 값은 반드시 보낸다
  (spec Edge Cases). 기다리는 값은 조작 대상마다 하나다.
- 손대지 않은 값은 Core의 원본 값으로 보낸다. 화면의 반올림 값(R10 표시 자릿수)을 다시 보내면 관절은 최대 0.005°, 위치는 최대 0.005 mm 달라진다.

## R10. 정량 값 (확정 — 2026-12-15 사용자 승인)

`docs/requirements.md §미결정` 정량 수용 기준 중 이 기능 몫이다. spec FR-013의 초당 20회와 0.5초는 2026-12-15 사용자 답으로 이미 확정됐다.
2026-12-15에 사용자가 아래 값과 정상 경로 6개의 Windows 화면 실행 비교 사용을 승인했다(헌법 III, tasks T006).

| 항목 | 확정 값 | 근거 |
| --- | --- | --- |
| 생존 신호 간격 `heartbeat_s` | `0.5 s` | 단절 판단 시간 안에 여러 번 보낼 수 있는 간격 |
| 단절 판단 시간 `timeout_s` | `2.0 s` | 앱의 가장 긴 멈춤(모델 로딩 + 컨텍스트 생성 약 0.6 s, R1)의 3배 이상 |
| 단절 표시 시간(합격 기준, spec FR-025) | 단절 뒤 `2.5 s` 이내 | `timeout_s` + 화면 반영 여유 0.5 s |
| 재연결 간격 `retry_interval_s` | `1.0 s` | 사용자가 기다릴 만하고 부하가 없음 |
| 상태 전송 빈도 `publish_hz` | `30` | 초당 20회 기준의 1.5배. R1에서 28회로 1배속 유지 |
| 화면 TCP 허용차 | 위치 `1e-6 m`, 방향 `1e-6 rad` | 같은 모델의 실측 차이 0.0 m. 화면 자릿수(0.01 mm, 0.01°)보다 훨씬 작음 |
| 1배속 허용 범위 | 실행 전체의 실제 시간이 목표 시간의 `±5 %` | R1 실측 +0.2 %. 일시정지 시간은 뺌 |
| 표시 자릿수 | 위치 `0.01 mm`, 각도 `0.01°`, 시간 `0.001 s` | 프로젝트 화면 단위에서 읽기 쉬운 자릿수 |
| 시험 반복 수 | 기능 시험 1회. 명령 반영 시간은 명령 종류마다 20회, 화면 갱신은 모드마다 정상 경로 6개 | 시간 측정은 흔들림이 있어 반복이 필요함 |
| 화면 실행과 GUI 없는 실행의 비교 | 판정·기록 상태 완전 일치 | 002 R13 결정성 |

**값을 두는 곳**: 합격 기준과 허용차(단절 표시 시간, TCP 허용차, 1배속 범위, spec FR-013의 초당 20회와 0.5초)는 `configs/validation/tolerances.yaml`의
`windows` 절, 생존 신호·단절 판단·전송 빈도는 `configs/service/default.yaml`, 재연결 간격은 `configs/visualization/default.toml`이다. Windows에는 YAML 패키지가
없으므로 TCP 허용차는 `welcome`으로 앱에 전달하고, Windows 시험은 Ubuntu에서 JSON으로 바꾼 값을 받는다. 같은 값을 두 파일에 적지 않는다.

**정상 경로 6개 사용 범위**: 기존 T047 정상 재생 합격 시험(기구학·물리)에 003 Windows 화면 실행 비교(기구학·물리)를 추가했다.
각 경로의 `approval.scope`에 두 범위를 함께 기록했다(`benchmark/e01_v6/paths/`). 이 확대는 2026-12-15에 승인됐다.

## R11. 실행 기록

- **Decision**: 화면에서 시작한 실행도 2단계 기록 폴더와 파일을 그대로 쓴다(`specs/002-benchmark-path-execution/contracts/replay-config-and-records.md`).
  `replay_run`에서 기록 시작·마무리 부분을 나눠 CLI와 서비스가 같은 코드를 쓴다. 서비스는 실행마다 2단계 형식의 실행 설정을 만들어
  `config.yaml`로 남기므로, 그 파일로 GUI 없이 같은 실행을 다시 할 수 있다. 서비스 실행에는 `events.csv`(시작·일시정지·재개·단절·재연결·종료의 시각과
  사유)를 더한다. 2단계 파일과 열은 바꾸지 않는다.
- **차이**: 서비스에서는 실행 뒤에도 `Simulation`이 남으므로 `resources_released`는 기록 파일이 닫히고 실행 스레드가 끝났는지를 뜻한다. CLI의 뜻은
  그대로다. `wall_time_s`에는 일시정지 시간이 들어가며, 일시정지 구간은 `events.csv`로 알 수 있다.

## R12. 시험 구성

- **Decision**:
  - **Ubuntu 자동 시험(pytest)**: 프로토콜, 목록, 세션, 서버(실제 로컬 소켓), 단절·중복·부분 메시지, 기록, 앱의 Qt 없는 부분. GUI가 없다.
  - **Windows 자동 시험(표준 `unittest`)**: `tests/windows/win_*.py`. 실제 앱 창과 Ubuntu의 실제 Core로 표시 값, 제어, 갱신 속도, 반영 시간,
    단절, 자원을 확인한다. Windows venv에 pytest가 없어 표준 라이브러리를 쓰고, 파일 이름을 달리해 Ubuntu의 pytest가 수집하지 않게 한다.
  - **사용자 확인**: 화면을 직접 보는 항목을 [quickstart.md](quickstart.md) §5 절차로 하고 결과를 `validation/windows-checklist.md`에 남긴다.
- **독립 기준값**(헌법 III): 화면 값은 같은 상태 메시지의 Core 원본 값과 비교한다. 화면 모델의 TCP와 형상 위치는 `tests/reference/ref_kinematics.py`(1단계의
  독립 구현)와 비교한다. 화면 실행의 판정은 같은 경로의 기존 기대값(원본 기대 결과, 해석적 fixture, 사용자 승인)과 비교하고, GUI 없는
  실행과의 일치는 일관성 확인으로만 쓴다. 단절·불일치는 시험용 가짜 상대(정해진 바이트를 보내는 서버·클라이언트)로 만든다.

## R13. 위험

| 위험 | 확인 시점 | 대응 |
| --- | --- | --- |
| 보이는 창에서 MuJoCo 렌더링이 안 되거나 느림 | 첫 실환경 확인(tasks Phase 2) | R7 대안(오프스크린 후 옮기기). 초당 20회를 못 맞추면 멈추고 보고 |
| WSL 네트워크 모드나 설정이 바뀌어 `127.0.0.1` 연결이 안 됨 | 같은 시점, quickstart 전제 | 주소와 포트를 설정으로 둠. 앱이 연결 실패와 주소를 표시 |
| 양쪽 MuJoCo 버전이 달라짐 | 연결 확인 | `MODEL_MISMATCH`로 거절하고 양쪽 버전을 표시. 패키지 변경은 사용자가 함 |
| 부하로 1배속을 못 지킴 | 실행 시험 | 결과는 바뀌지 않음(R6). 실제 배율을 `events.csv`에 기록하고 범위를 넘으면 보고 |
