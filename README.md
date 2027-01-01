# MotionLab

6축 로봇 UR5e의 시뮬레이션 개발 환경이다. 로봇과 장면을 구성해 기구학·동역학·충돌을 계산하고, 주어진 관절 경로를 기구학적 재생과
물리 기반 실행으로 검증한다. 계산은 Ubuntu(WSL2)의 Core가 맡고, 화면은 Windows 앱이 맡는다.

## 실행

Ubuntu 명령은 저장소 루트에서 실행한다. `PY`는 Ubuntu `motionlab` 환경의 Python이다. 로봇 모델 `third_party/menagerie/`는 Git에 없으므로
로컬에 있어야 한다([아키텍처](docs/architecture.md)).

1. Core를 켠다.

   ```bash
   PY=/home/seolj/miniforge3/envs/motionlab/bin/python
   PYTHONPATH=core $PY -m motionlab_core.service --config configs/service/default.yaml
   ```

2. Windows PowerShell에서 앱을 연다.

   ```powershell
   & 'C:\Workspace\Environments\robot-control-playground-viewer\.venv\Scripts\python.exe' '\\wsl.localhost\Ubuntu-24.04\home\seolj\Workspace\projects\MotionLab\visualization\run_viewer.py'
   ```

Ubuntu 전체 시험은 `$PY -m pytest -rs`로 실행한다.

## 폴더

| 위치 | 내용 |
| --- | --- |
| `core/` | 계산·검증 Core와 통신 코드 |
| `visualization/` | Windows 앱 |
| `benchmark/` | 공식 Benchmark와 제작 도구([안내](benchmark/README.md)) |
| `configs/` | 장면, 충돌 정책, 허용차, 서비스 설정 |
| `tests/` | Ubuntu·Windows 시험과 성능 비교 도구 |
| `records/` | 단계별 시험·성능 결과 요약 |
| `docs/` | 프로젝트 문서([개요](docs/project-overview.md), [로드맵](docs/roadmap.md)) |
| `specs/`, `kickoff/` | 단계별 명세·검증 기록과 착수 문서 |
| `runs/`, `experiment/` | 로컬 실행 기록과 실험(Git 미추적) |
