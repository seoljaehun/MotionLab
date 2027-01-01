# Core 최적화 반영 전 확인

> 이 문서가 가리키는 `experiment/core-optimization/` 자료와 `runs/perf/` 기록은 2027-01-01에 지웠다. 결론은 [preliminary-experiments.md](preliminary-experiments.md)에 있다.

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

## T004–T008 — 비교 도구 및 base 대 base 검증

- 기준·후보: 모두 `3dc47cc7176bed7199d2fe15bbf565b30f7e3571`. 각각 독립 사본에서 동일 Ubuntu 인터프리터 실행.
- 배치: `runs/perf/phase2-base-self-final-20261218/`. `sources.json`의 Core·설정·Menagerie 자산 69개 해시가 양쪽 동일. `env-before.json`에 환경을 기록했다. 샌드박스에서 Windows 전원 모드·AC 연결은 조회되지 않아 미측정으로 기록했다.
- 기존 예시 YAML은 경로만 바꾸고 시간 정보 없는 경로에는 E11 승인 시간표(constant_joint_speed, 0.5 rad/s, 최소 0.1 s)를 명시했다(contracts/perf-comparison.md §조건, research R7). 기록 옵션과 허용차는 기존 설정을 따른다.

실행 명령:

```bash
PY=/home/seolj/miniforge3/envs/motionlab/bin/python
$PY tests/perf/prepare.py --batch phase2-base-self-final-20261218 --base 3dc47cc --candidate 3dc47cc
$PY tests/perf/compare.py --batch phase2-base-self-final-20261218 --diagnostics --replays --benchmark
```

| 비교 | 작업량 및 결과 | 차이 |
| --- | --- | --- |
| 충돌 진단 | 기본·Box·Multi 장면, 각 61 관절 상태의 상태·거리·구간 검사와 오류·경계 검사 | 0 |
| 회전 진단 | 236 행렬, 183 FK 상태의 TCP·링크 Pose | 0 |
| Pose 오차 | 219쌍, float64 비트 비교 및 오류 | 0 |
| 재생 | 11조건(양쪽 합계 22회) | 0 |
| Benchmark | 양쪽 각각 36사례, MATCH 28 / MISMATCH 8 | 0 |
| Benchmark 원본 | 승인 파일 25개 SHA-256 원본 전후·사본 동일 | 0 |

재생 작업량:

| 조건 | 표본 | step | 판정 |
| --- | ---: | ---: | --- |
| W-K-FREE, C-K-FREE | 172 | 0 | VALID |
| W-K-BOX | 331 | 0 | VALID |
| W-K-CYL, C-K-CYL | 593 | 0 | VALID |
| W-K-EDGE | 315 | 0 | INVALID(기대 충돌) |
| W-P-FREE, C-P-FREE | — | 1,855 | PASS |
| W-P-BOX | — | 2,647 | PASS |
| W-P-CYL, C-P-CYL | — | 3,957 | PASS |

모든 작업량이 계약의 E11 참고값과 일치했다. 비교 명령 종료 코드 0. 원시 기록과
`compare-diagnostics.json`·`compare-replays.json`·`compare-benchmark.json`을 배치에 보존했다.

추가 확인:

- `phase2-worktree-smoke-20261218` 배치에서 `--candidate WORKTREE` 준비 성공. 추적·미추적 파일 복사, 미추적 파일 5개 목록 및 diff 해시 기록, 11조건 YAML 생성, Core·설정·자산 해시 일치를 확인했다.
- 임시 기록을 사용한 비교 도구 오류 검증에서 summary의 판정 변경을 검출하고, 미등록 열과 config 해시 불일치를 각각 오류로 처리함을 확인했다.
- 처음 `phase2-base-self-20261218` 배치의 진단은 홈부터 랜덤 관절 상태까지 매번 긴 구간을 검사해 소요가 커졌다. 종료 코드 130으로 중단하고, 동일 고정 seed 상태 주변 구간과 거리 경계·오류 진단을 사용하는 최종 도구로 새 배치를 실행해 위 결과를 얻었다. 최초 배치의 결과는 판정에 사용하지 않았다.
- `git diff --name-only 3dc47cc -- core configs benchmark visualization` 출력 없음. 성능 측정과 전체 회귀 pytest는 해당 후속 Phase에서 실행한다.

T004–T008 완료.
