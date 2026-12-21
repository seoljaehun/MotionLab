# Windows 기반 시험 기록 (T017)

- 실행일: 2026-12-21 (KST). 기준 커밋 `c863d79b3` + Phase 2 미커밋 변경(T005–T016).
- 명령(Windows PowerShell, `AGENTS.md`의 `&` 호출. WSL 셸에서 `powershell.exe -NoProfile -Command`로 시작):
  `& 'C:\Workspace\Environments\robot-control-playground-viewer\.venv\Scripts\python.exe' '\\wsl.localhost\Ubuntu-24.04\home\seolj\Workspace\projects\MotionLab\tests\windows\run.py'`
- 서비스 설정: `tests/windows/service.yaml`(시험 카탈로그 `tests/fixtures/benchmark-gen/catalogs/catalog.yaml`+`review.yaml`,
  `show_review: true`), 오류 사례 시험만 `tests/windows/service-errors.yaml`(`windows-errors.yaml`). 공식 `benchmark/catalog.yaml`은
  아직 비어 있다(Phase 5에서 채움).
- 기록 폴더(Git 미추적): `runs/windows/<run_id>/`(`summary.csv`, 화면 캡처).

## 결과

| 회차 | run_id | 범위 | 결과 |
| --- | --- | --- | --- |
| 1 | `20261221T133137.228894Z` | `win_benchmark.py` 단독(첫 실행) | 7개 중 5 실패: 새 시험이 빈 표시를 `""`로 기대(패널은 `—`로 표시). 시험 기대값 수정 |
| 2 | `20261221T133227.134497Z` | `win_benchmark.py` 단독 | 7개 통과 |
| 3 | `20261221T133309.574353Z` | 전체 30개 | 27 통과, 3 실패(아래) |
| 4 | `20261221T134036.807931Z`, `…134215…`, `…134439…` | `win_execution.py` 5, `win_connection.py` 8, `win_display.py` 5 | 모두 통과 |
| 5 | `20261221T134531.513813Z` | 전체 30개 | **30 통과** (414 s) |

### 회차 3의 실패

| 시험 | 내용 | 원인·처리 |
| --- | --- | --- |
| `win_display.MismatchTest.test_differences_are_shown_as_mismatch` (protocol) | `REJECTED`가 15 s 안에 오지 않음 | 시험 자료가 "다른 버전"으로 `protocol=2`를 고정해 둠. 현재 버전이 2가 되어 차이가 없어짐. 이전 버전 1로 바꿈(같은 의도) |
| `win_execution.ExecutionTest.test_approved_paths_give_the_headless_judgement` | 첫 사례 선택(`scene/default` → `case/open-space/pan-left`) 뒤 장면이 10 s 안에 바뀌지 않음. Core 기록: 앱 연결이 `TIMEOUT`(2 s 동안 heartbeat 없음)으로 닫힌 뒤 재연결 | 회차 4·5에서 재현되지 않음. 원인 미확인(앱 주 스레드가 몇 초 멈춘 것으로 보이나 근거 없음) |
| `win_connection.ConnectionTest.test_closed_app_process_ends_and_core_takes_the_next_one` | 별도 프로세스 앱을 창 닫기로 끝낸 뒤 `bye(APP_CLOSED)`가 10 s 안에 relay에 보이지 않음. Core 기록: `TCP_CLOSED` | 회차 4·5에서 재현되지 않음. 원인 미확인 |

간헐 실패 두 건은 이 단계의 변경과 관련이 있는지 확인하지 못했다. 같은 시험이 이후 두 번(파일 단독, 전체) 통과했다.

## 확인된 것 (회차 5)

- `win_benchmark.py`(T016, 7개): 유형 목록 = 준비된 장면+`types.yaml` 10개 순서, 유형 변경 시 사례 선택·설명 비움, 검토 후보 "승인 대기"
  표시, 사례 적용 뒤 `scene_id`·`start_q`·`reference_goal_q`·경로 목록이 카탈로그와 같음, 설명·의도·기대 직접 판정 표시, 화면 값이 Core와
  같음; `arc-detour`의 두 경로 × 두 모드에서 시작·일시정지·재개·정지·초기화와 실행 중 사례 변경 잠금 문구; 사례 전환 시 이전 결과·경로
  목록 정리, 준비된 장면에는 목표 마커 없음; 오류 사례 4개(없는 파일 `INVALID_CONFIG`, 장면 ID·해시·충돌 정책 해시
  `MODEL_SCENE_MISMATCH`)의 code·이유 표시와 [적용] 비활성; 사례 A→B를 응답 전에 다섯 번 번갈아 골라도 화면이 B로 끝나고 B가 그려진 뒤
  A가 그려지지 않으며 `select_scene`은 2개 이하; 같은 사례 [적용] 10번 연타에 `select_scene` 1개; 사례 화면에서 통신 단절 표시와
  재연결 뒤 사례 유지; 목표 마커는 모델 형상이 아닌 그림(모델 geom 수 변화 없음, 색 `_GOAL_RGBA`, 위치·방향 = `goal_tcp_pose`), 장애물
  색 = `appearance`.
- 기존 Windows 시험 23개: 시험 카탈로그 사례·경로로 옮긴 뒤 통과. 경로 실행 판정이 Ubuntu headless 재실행과 같음(`win_execution`).

## 측정 (회차 5, `summary.csv`)

| 항목 | 값 |
| --- | --- |
| 표시 갱신률(경로 실행 10개 조건) | 29.26–30.45 Hz |
| 명령 반영 최대(start/pause/resume/stop/reset) | 0.196 / 0.058 / 0.047 / 0.071 / 0.059 s |
| 편집 반영 최대(set_joints / edit_obstacle / select_scene) | 0.039 / 0.354 / 0.236 s |
| 단절 표시 최대(closed / silent) | 0.035 / 1.613 s |
| 다음 앱 연결 | 0.247 s |

판정 기준값은 `configs/validation/tolerances.yaml`의 `windows_*` 항목이며 시험이 직접 비교한다(모두 통과).
