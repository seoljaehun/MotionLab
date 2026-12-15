# Quickstart: Windows 연동 및 완료 검증 절차

구현이 끝난 뒤 기능을 끝까지 확인하는 실행 안내다. 통신은 [contracts/protocol.md](contracts/protocol.md), 서비스는 [contracts/service.md](contracts/service.md),
화면은 [contracts/viewer.md](contracts/viewer.md)를 본다.

## 전제

- Ubuntu: 1·2단계와 같은 환경(`specs/001-core-foundation/quickstart.md §전제`). Windows: `kickoff/windows-integration.md §확인된 환경과 실환경 확인`의 venv.
  새로 설치할 패키지는 없다. 양쪽 MuJoCo 버전이 같아야 한다.
- research R10의 값과 정상 경로의 사용 범위가 승인돼 있어야 한다.
- Ubuntu 명령은 저장소 루트에서, Windows 명령은 Windows PowerShell에서 실행한다.

```bash
PY=/home/seolj/miniforge3/envs/motionlab/bin/python
```

## 1. Ubuntu 시험 전체 (spec SC-011)

```bash
$PY -m pytest -rs
```

기대: 1·2단계와 이 기능의 Ubuntu 시험이 모두 통과한다. Windows 앱과 GUI가 필요 없다.

## 2. Core 시작 (User Story 1)

```bash
PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/default.yaml
```

기대: `listening on 127.0.0.1:<port>`가 나오고 계속 실행된다.

## 3. Windows 자동 시험 (User Story 1–4)

§2의 Core는 끄고 실행한다. 시험이 자기 Core를 WSL에서 시작하고 끝낸다. 시험 중 앱 창이 열리고 닫힌다.

```powershell
$repo = '\\wsl.localhost\Ubuntu-24.04\home\seolj\Workspace\projects\MotionLab'
& 'C:\Workspace\Environments\robot-control-playground-viewer\.venv\Scripts\python.exe' "$repo\tests\windows\run.py"
```

기대: 모두 통과하고, 화면 갱신 횟수·명령 반영 시간·TCP 표시 차이가 `runs/windows/<RunId>/summary.csv`에 남는다(spec SC-002, SC-014, SC-015).
깨진 모델을 거절하는 시험 때문에 명령을 실행한 폴더에 `MUJOCO_LOG.TXT`(`Model missing header ID`)가 생길 수 있다. 정상이며 지워도 된다.

## 4. Windows 앱 실행

§2처럼 Core를 켜고 [contracts/viewer.md](contracts/viewer.md) §실행의 명령으로 앱을 연다.

## 5. 사용자 확인 (User Story 5)

사용자가 직접 화면을 보고 확인한다. 결과는 `validation/windows-checklist.md`에 항목마다 입력, 기대 결과, 실제 결과(성공·실패·미실행), 확인자, 날짜,
Windows 환경을 적는다.

| # | 할 일 | 기대 | spec |
| --- | --- | --- | --- |
| 1 | 기본 장면, `three-obstacles`, Benchmark 장면 하나를 적용 | 로봇·바닥·베이스 원통·장애물이 모두 보임 | SC-001 |
| 2 | 카메라 회전·이동·확대·축소·초기화 | 시점만 바뀌고 상태 값은 그대로 | FR-011 |
| 3 | 관절각 조작, 한계 밖 값 입력 | 자세와 TCP가 바뀜. 한계 밖은 거절되고 이유가 보임 | FR-017 |
| 4 | 장애물을 로봇 쪽으로 옮김 | 관절각은 그대로, 충돌 표시와 거리가 바뀜 | FR-015, FR-016 |
| 5 | 정상 경로를 두 모드로 실행하고 일시정지·재개·정지·초기화 | 움직임이 보이고, 물리 기반 실행에서 참조·실제·오차와 TCP 표식이 보임. 판정이 나옴 | SC-003, SC-004 |
| 6 | 기대 충돌 경로를 두 모드로 실행 | 무효·금지 접촉과 형상쌍이 성공과 다르게 보임 | FR-023 |
| 7 | 경로가 없는 Benchmark 사례 선택 | 장면과 시작·목표 자세, 재검증 결과가 보이고 실행은 막힘 | FR-019 |
| 8 | 실행 중 Core를 `Ctrl+C`로 종료하고 다시 시작 | 끊김 표시, 이전 값이 현재가 아님을 표시, 자동 재연결 | FR-025, FR-028 |
| 9 | 실행 중 앱을 닫고 다시 열기 | Core가 일시정지한 실행이 보이고 재개할 수 있음 | FR-026 |
| 10 | 앱을 하나 더 실행 | 사용 중이라 거절됨. 첫 앱은 그대로 | FR-006 |
| 11 | 평소 쓰는 화면 배율에서 창을 줄이고 키우기(배율과 해상도를 환경에 적음) | 한글·숫자·단위가 깨지거나 잘리지 않음 | FR-009, FR-010 |

## 6. 완료 검증 (spec SC-013)

`validation/completion-report.md`에서 `docs/project-overview.md §프로젝트 성공 기준`의 기준마다 1–3단계의 시험 결과나 사용자 확인 기록이 연결돼 있는지
확인한다. 증거가 없거나 미실행인 기준은 미충족으로 남긴다.

## 7. 원본 자산 보존

```bash
$PY -m pytest tests/integration/test_asset_integrity.py -q
```

기대: Menagerie 원본이 바뀌지 않았다(`docs/requirements.md CON-002`).
