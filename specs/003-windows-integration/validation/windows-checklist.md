# Windows 사용자 확인 (T057, T058)

실제 Windows 화면에서 **사용자가 직접 확인한 결과만** 적는다([quickstart.md](../quickstart.md) §5, spec FR-032). 자동 시험의 통과로 대신하지 않는다.
실제 결과는 성공·실패·미실행 중 하나이며, 실패면 본 내용을 함께 적는다.

## 준비

Ubuntu에서 저장소 루트로 이동해 Core를 켠다. `listening on 127.0.0.1:47581`이 나와야 한다.

```bash
PYTHONPATH=core /home/seolj/miniforge3/envs/motionlab/bin/python -m motionlab_core.service --config configs/service/default.yaml
```

Windows PowerShell에서 앱을 연다.

```powershell
& 'C:\Workspace\Environments\robot-control-playground-viewer\.venv\Scripts\python.exe' '\\wsl.localhost\Ubuntu-24.04\home\seolj\Workspace\projects\MotionLab\visualization\run_viewer.py'
```

## Windows 환경

| 항목 | 값 |
| --- | --- |
| OS, GPU, 패키지 | [windows-environment.md](windows-environment.md)와 같은지 확인: 미확인 |
| 화면 해상도 | 미기록 |
| 화면 배율 | 미기록 |

## 확인 항목

| # | 입력 | 기대 결과 | 실제 결과 | 확인자 | 날짜 | Windows 환경 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 장면 목록에서 `default`, `three-obstacles`, `DEV-OBS-MULTI-simple`을 차례로 [적용] | 로봇·바닥·베이스 원통·장애물이 모두 보임. `default`에는 장애물이 없음 (SC-001) | 미실행 | | | |
| 2 | 3차원 화면에서 왼쪽 끌기, 오른쪽 끌기, 휠, [시점 초기화] | 회전·이동·확대·축소·초기화가 되고 관절각·TCP 값은 그대로 (FR-011) | 미실행 | | | |
| 3 | 관절 슬라이더를 움직임. `elbow`에 `200`을 입력하고 Enter | 자세와 TCP가 바뀜. `200`은 거절되어 이전 값으로 돌아가고 "마지막 조작"에 이유가 보임 (FR-017) | 미실행 | | | |
| 4 | `three-obstacles`를 [적용]해 시작 자세로 되돌린 뒤, 장애물 `ball`의 위치를 X `-134`, Y `492`, Z `488`로 바꿈 | 관절각은 그대로, 충돌 판정이 "충돌"로 바뀌고 `ball`의 형상쌍과 거리가 보임 (FR-015, FR-016) | 미실행 | | | |
| 5 | `DEV-OBS-CYL-simple`을 [적용]하고 경로를 두 모드로 각각 끝까지 실행. 다시 실행해 [일시정지] [재개] [정지] [초기화] | 움직임이 보이고 버튼대로 상태가 바뀜. 끝까지 실행하면 "성공". 물리 기반 실행에서 참조·실제·오차와 TCP 표식이 보임 (SC-003, SC-004) | 미실행 | | | |
| 6 | `EDGE-HIT-OBS-simple`을 [적용]하고 경로를 두 모드로 실행 | 기구학적 재생은 충돌, 물리 기반 실행은 금지 접촉과 형상쌍이 "실패"로 보여 성공과 구분됨 (FR-023) | 미실행 | | | |
| 7 | `DEV-NARROW-simple`을 [적용]하고 [시작 자세 보기], [목표 자세 보기] | 장면과 두 자세, 재검증 비교 결과가 보임. [시작]은 막히고 맞는 경로가 없다는 안내가 보임 (FR-019) | 미실행 | | | |
| 8 | `DEV-OBS-CYL-simple`의 경로를 물리 기반 실행으로 시작하고, 끝나기 전(약 6초)에 Core 터미널에서 `Ctrl+C`. 잠시 뒤 Core를 다시 시작 | "끊김"과 "현재 상태 아님"이 보이고 조작이 막힘. Core가 켜지면 저절로 다시 연결됨 (FR-025, FR-028) | 미실행 | | | |
| 9 | `DEV-OBS-CYL-simple`의 경로를 물리 기반 실행으로 시작하고, 끝나기 전(약 6초)에 앱을 닫고(확인 창에서 [닫기]) 다시 열기. [재개] | 일시정지된 실행과 "통신이 끊겨 멈춤"이 보이고, 재개하면 끝까지 실행됨 (FR-026) | 미실행 | | | |
| 10 | 앱이 연결된 상태에서 새 PowerShell로 앱을 하나 더 실행 | 두 번째 앱은 "다른 앱이 사용 중"으로 거절됨. 첫 앱은 그대로 동작 (FR-006) | 미실행 | | | |
| 11 | 평소 쓰는 화면 배율에서 창을 줄이고 키움 | 한글·숫자·단위가 깨지거나 잘리지 않음. 좁으면 스크롤됨 (FR-009, FR-010) | 미실행 | | | |

## 실패와 재확인 기록

없음.
