# Core 최적화 반영 전 확인

## T001 — 기준 소스 및 패치

- 확인일: 2026-12-18 (KST).
- 현재 HEAD: `17deeaf1190d848af73c2701c1a2eefb54e6af88`.
- `git diff --stat fccf01c 3dc47cc -- core configs tests benchmark visualization`: 출력 없음, 종료 코드 0.
- `git diff --stat 3dc47cc HEAD -- core configs tests benchmark visualization`: 출력 없음, 종료 코드 0. 두 커밋 사이 변경은 004 기능 문서뿐이며 시험 설정도 같다.
- 착수 시 작업 트리 Clean. 명세·설계·작업 목록의 최신성 확인 및 요구사항 체크리스트 16/16, 최적화 체크리스트 37/37 통과.

`experiment/core-optimization/e11-integration-validation/patches/manifest.json` 및 research R1 대조:

| 패치 | 실제 SHA-256 | 결과 |
| --- | --- | --- |
| `e05-results-only.patch` | `e2be9fad4d06ea9664dd2b5237f1328c1c15d639d91f40f750cea301f56c4cc4` | 일치 |
| `e06-rotation-check.patch` | `e6f0577882a8e165b479c36ca017cb6cf229ef26688b8f47dedd247def2a8e7a` | 일치 |
| `e11-integrated.patch` | `789270edacd8c0b7adf980d77eb0e4be58aa38e5062a30cfb6d37752b65a7243` | 일치 |

E05·E06 각 파일에 `git apply --check -p2 <patch>`를 실행해 모두 종료 코드 0 및 출력 없음 확인. T001 PASS.

## T002 — 실행 환경

| 항목 | Ubuntu | Windows |
| --- | --- | --- |
| 인터프리터 | `/home/seolj/miniforge3/envs/motionlab/bin/python` | `C:\Workspace\Environments\robot-control-playground-viewer\.venv\Scripts\python.exe` |
| Python | 3.14.8 | 3.14.8 |
| MuJoCo | 3.17.0 | 3.17.0 |
| NumPy | 2.4.6 | 2.4.6 |
| SciPy | 1.18.1 | 미설치 (`ModuleNotFoundError: No module named 'scipy'`) |
| pytest | 9.0.2 | 미확인 |

Ubuntu Python에서 직접 import하고 Windows PowerShell에서 venv Python을 `&`로 호출해 import했다. Windows 호출은 최초 WSL 소켓 제약으로 실패하여 승인된 샌드박스 외부 호출로 재확인했다. 공통 버전과 Ubuntu SciPy·pytest 버전은 E11 `RESULTS.md`의 환경 기록과 일치한다. Windows의 SciPy 미설치는 `specs/003-windows-integration/research.md` R1 기록과 일치하며 Windows Viewer 환경에서는 요구되지 않는다. 패키지 변경 없음. T002 완료.

## T003 — 변경 전 Ubuntu 전체 시험

- 명령: `/home/seolj/miniforge3/envs/motionlab/bin/python -m pytest -rs`.
- `3dc47cc`와 현재 HEAD의 차이는 004 기능 문서뿐임을 `git diff --name-only 3dc47cc HEAD`로 확인했다. 실제 시험은 현재 브랜치의 동일한 기준 소스·설정·시험과 로컬 원본 자산을 사용했다.
- 첫 실행(샌드박스): 수집 1,359개, 통과 1,267개, 실패 21개, 오류 71개, skip 0개, 206.59초, 종료 코드 1. TCP 소켓 생성이 `PermissionError: [Errno 1] Operation not permitted`로 차단됨. 전체 재실행으로 기준 결과를 확인한다.
- 승인된 샌드박스 외부 전체 재실행(같은 명령): 수집 1,359개, 통과 1,358개, 실패 1개, 오류 0개, skip 0개, 267.57초, 종료 코드 1.
- 실패 시험: `tests/integration/test_service_disconnect.py::test_silent_connection_gives_way_to_another_app`. 두 번째 앱의 `welcome` 기대 응답 대신 `reject` / `BUSY` (`another app is connected`)를 받음.
- E11 `RESULTS.md`의 시험 결과에도 해당 시험의 독립 실험 중 간헐적 실패 이력이 기록되어 있다. 동일한 승인 환경에서 `/home/seolj/miniforge3/envs/motionlab/bin/python -m pytest -rs tests/integration/test_service_disconnect.py::test_silent_connection_gives_way_to_another_app` 실행 결과 1개 통과, 2.46초, 종료 코드 0. 기존 간헐적 실패와 일치하는 관측이며 정확한 발생 원인은 확인하지 않았다.
- SC-001의 변경 전 수집 기준은 1,359개, skip 목록은 비어 있다. 전체 재실행의 실패 1건과 개별 재확인 통과를 함께 기록한다. 전체 1,359개가 단일 세션에서 모두 통과한 것은 확인하지 못했다. 코드·시험 입력·임계값 변경 없이 T003의 기준 시험 실행 및 기록을 완료했다.
