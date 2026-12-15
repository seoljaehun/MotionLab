# Contract: Windows 앱 화면과 조작

화면이 보여야 할 것과 조작의 뜻을 정한다. 위젯 배치와 색은 구현에서 정하되 아래 항목은 빠짐없이 있어야 한다. 연결 상태는
[data-model.md](../data-model.md) §ViewerConnection, 명령은 [protocol.md](protocol.md)를 따른다.

## 실행

Windows PowerShell에서 실행한다(`AGENTS.md`).

```powershell
& 'C:\Workspace\Environments\robot-control-playground-viewer\.venv\Scripts\python.exe' '\\wsl.localhost\Ubuntu-24.04\home\seolj\Workspace\projects\MotionLab\visualization\run_viewer.py'
```

TCP 표시 검사 허용차와 생존 신호 값은 앱 설정에 두지 않고 `welcome`으로 받는다.

`--config <toml>`을 생략하면 `configs/visualization/default.toml`을 쓴다. 알 수 없는 키나 잘못된 값은 창을 열기 전에 오류로 끝난다.

| 키 | 의미 |
| --- | --- |
| `host`, `port` | 연결할 Core 주소. 기본 `127.0.0.1`과 서비스 기본 포트 |
| `connect_timeout_s`, `retry_interval_s` | `welcome`을 받기 전까지 아무것도 받지 못할 때의 제한 시간, 재연결 간격(research R10) |
| `max_fps` | 화면 갱신 상한. 물리 step과 무관하다 |
| `shadows`, `reflections`, `msaa` | 기본 `false`, `false`, `2`(research R7) |
| `camera` | 초기 시점: `azimuth`, `elevation`, `distance`, `lookat` |

## 화면 영역

| 영역 | 항목 |
| --- | --- |
| 연결 | 상태(연결 안 됨·연결 중·정상·끊김·거절·불일치)와 이유, 주소, 자동 재시도 여부, 마지막 정상 상태의 시각, [지금 연결], [자동 재시도 멈춤/시작] |
| 식별 | 모델 ID, 장면 이름과 ID, 편집됨 표시 |
| 장면 | 장면 목록(준비된 장면·Benchmark 구분), Benchmark의 비교 상태·사유·용도, [적용], [시작 자세 보기], [목표 자세 보기] |
| 장애물 | 장애물 선택, 위치(mm), 방향 RPY(°), 크기(mm, 형상별 항목 이름), 거절 이유 |
| 관절 | 관절 6개의 값(°) 입력과 슬라이더. 범위는 `welcome.joint_ranges` |
| 실행 | 현재 장면의 경로 목록(용도·승인 여부), 모드, [시작] [일시정지] [재개] [정지] [초기화], 실행 상태, 진행 위치, 일시정지 이유 |
| 상태 값 | 관절각(°), TCP 위치(mm)·RPY(°), 시뮬레이션 시간(s), 충돌 판정, 형상쌍, 최소 거리(mm) |
| 추종 | 물리 기반 실행일 때 관절별 참조·실제·오차(°), TCP 위치 오차(mm) |
| 결과 | `outcome`과 근거, 기록 폴더. 성공은 `VALID`·`PASS`뿐이다 |
| 성능 | 화면 갱신 횟수/초, 마지막 명령 반영 시간, 물리 timestep과 step 수 |
| 3차원 | 로봇, 바닥, 베이스 원통, 장애물, 물리 기반 실행의 참조 TCP 표식 |

## 표시 규칙

- 모든 값에 단위를 적는다. 변환은 `motionlab_protocol`의 계수로만 한다.
- 로봇 자세는 상태의 `positions`만 쓴다. 참조 자세의 로봇은 그리지 않는다(spec FR-022).
- 충돌 판정은 `VALID` "충돌 없음", `INVALID` "충돌", `INCOMPLETE` "검사 미완료"로 서로 다르게 표시한다.
- `LIVE`가 아니면 3차원 화면과 상태 값에 "현재 상태 아님"을 겹쳐 표시하고 조작을 막는다. 마지막 값을 지우지는 않는다.
- 한 번 그릴 때 쓰는 값은 모두 한 `snapshot`에서 온다.
- 오류는 code, 문제 항목, 이유를 함께 보인다. 입력 오류·검사 미완료·통신 단절·모델이나 장면 불일치·통신 형식 불일치는 다른 문구를 쓴다.
- 현재 장면에 맞는 경로가 없으면 [시작]을 막고 이유를 보인다. 편집한 장면이면 "원래 장면을 다시 적용하면 경로를 쓸 수 있음"을 함께 알린다.
- 실행이 `READY`·`RUNNING`·`PAUSED`면 장면·장애물·관절 입력을 막고 "실행을 끝내야 편집할 수 있음"을 알린다.

- 창 크기와 Windows 화면 배율이 달라도 한글과 숫자·단위가 깨지거나 잘리지 않아야 한다. 좁으면 영역을 스크롤한다.
- 창을 최소화하면 그리기만 멈추고 수신과 `ping`은 계속한다. 다시 보이면 최신 상태를 그린다.

## 조작 규칙

- [초기화]는 현재 장면의 초기 상태로 되돌리며 편집한 장애물은 유지한다. 원래 장애물로 되돌리는 것은 장면 [적용]이다.
- 카메라: 왼쪽 끌기 회전, 오른쪽 끌기 이동, 휠 확대·축소, [시점 초기화]. Core에 아무것도 보내지 않는다.
- 슬라이더와 끌기 입력은 응답을 받은 뒤 가장 최근 값 하나만 보낸다(research R9). 숫자 입력은 확정(Enter·포커스 이동) 때 보낸다.
- 거절되면 입력 칸을 Core의 현재 값으로 되돌리고 이유를 남긴다.
- 창을 닫으면 `bye(APP_CLOSED)`를 보내고 소켓, 타이머, OpenGL 자원을 정리한 뒤 종료한다. 실행 중이면 Core가 일시정지함을 닫기 전에 알린다.
