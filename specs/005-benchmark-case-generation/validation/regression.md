# 전체 회귀와 재현 (T061, T062, T064)

- 실행일: 2026-12-31 (KST). 기준 커밋: `dff11f87d`. 모든 실행 전에 코드·설정·시험·자산은 이 커밋과 같았다.

## T061 — Ubuntu 전체 시험 (spec SC-007)

- 명령: quickstart §6의 Ubuntu 명령(결과 목록용 `--junitxml`만 추가).
- 기록: `baseline/benchmark-case-generation/pytest-final/20261231T082920Z-8c5ca8/summary.csv`(`git_dirty=false`)

| | 착수 기준선(T002, `a929465a3`) | 최종(`dff11f87d`) |
| --- | --- | --- |
| 수집 / 통과 | 1,461 / 1,461 | 1,833 / 1,833 |
| 실패 · 오류 · skip | 0 · 0 · 0 | 0 · 0 · 0 |
| 시간 / 최대 RSS | 230 s / 788.8 MiB | 486 s / 946.5 MiB |

skip 목록은 양쪽 모두 비어 있다. 패키지 버전은 기준선과 같다.

**시험 목록 대조** — 두 커밋의 `pytest --collect-only` 목록을 비교했다. 1,444개는 이름이 같고, 389개가 늘고, 17개 이름이 없어졌다.
없어진 17개는 모두 E01 입력을 새 입력으로 바꾸면서 이름이 달라진 것이다. 설명할 수 없는 감소는 없다.

| 없어진 이름 | 수 | 대신하는 시험 | 근거 |
| --- | --- | --- | --- |
| `test_replay_benchmark_paths.py` E01 승인 경로 | 6 | 같은 시험의 공식 참조 경로 29개 | [e01-inventory.md](e01-inventory.md) §6 |
| `test_replay_benchmark_collision.py` E01 기대 충돌 경로 | 8 | `..._invalid_with_intended_category` 27개(공식 직접 경로 26, base 1) | 같은 §6 |
| `test_replay_benchmark_collision.py::test_expected_collision_paths_exist` | 1 | `test_expected_collision_paths_cover_every_category`(존재 확인에 네 범주 확인을 더함) | 같은 §6 |
| `test_service_catalog.py::test_unusable_revalidation_marks_only_affected_cases` | 1 | `test_unusable_asset_marks_only_affected_cases`(문제 있는 사례만 오류로 표시) | 같은 문서 §1 |
| `test_viewer_presenter.py::test_scene_options_describe_benchmark_cases` | 1 | `test_scene_options_of_a_plain_scene_and_an_error`, `test_case_list_marks_review_limited_and_error_cases` | 같은 문서 §1 |

## T062 — Windows 전체 시험 (spec SC-008의 자동 시험 부분)

- 명령: quickstart §6의 Windows 명령. WSL에서 `powershell.exe`를 열어 `&`로 호출했다.
- 기록(Git 미추적): `runs/windows/20261231T084043.149039Z/`
- 결과: **30개 모두 통과**, 실패·오류·skip 0. 473 s.

| 항목 | 측정값 | 기준(`configs/validation/tolerances.yaml` `windows`) |
| --- | --- | --- |
| 공식 사례 경로 7개 × 두 모드의 화면 갱신 | 29.7–30.5 Hz | 20 Hz 이상 |
| 명령·편집 반영 최대 | 0.314 s (`start`) | 0.5 s 이하 |
| 단절 표시 최대 (연결 닫힘 / 무응답) | 0.046 / 2.051 s | 2.5 s 이하 |
| 화면 TCP와 Core의 위치 차 | 0 m | 1e-6 m 이하 |

범위: 공식 카탈로그로 실행하는 자동 시험은 사례 7개다. 선택·전환·오류 시험은 시험 카탈로그를 쓴다. 공식 사례 29개 전체의
실화면 확인은 [windows-checklist.md](windows-checklist.md)에서 한다.

## T064 — 재현 확인 (spec SC-010)

quickstart §5의 두 명령을 다시 실행했다. 대조 범위는 data-model §다시 검증할 때의 대조와 같다.

| 실행 | 작업 트리 | 결과 | 기록(Git 미추적) |
| --- | --- | --- | --- |
| `revalidate-catalog` 전체, 1차 | 미추적 파일 1개(T061 `summary.csv`) | 29개 MATCH, 차이 0 | `runs/casegen/revalidate-20261231T083737Z/` |
| 같은 명령, 2차 | 미추적 파일 1개(`MUJOCO_LOG.TXT`, Windows 시험 부산물) | 29개 MATCH, 차이 0 | `runs/casegen/revalidate-20261231T084848Z/` |
| 같은 검사를 3묶음(10·10·9개)으로 나눠 동시 실행 | **깨끗함**(`git_dirty: false`) | 29개 MATCH, 차이 0 | `runs/casegen/clean-tree-20261231/part-{0,1,2}/` |
| `test_benchmark_official.py`, `test_e01_active_refs.py` | 1차와 같음 | 78 통과 | — |

깨끗한 트리 조건은 세 번째 실행으로 충족했다. 이 실행은 CLI와 같은 함수(`cmd_revalidate_catalog`)에 사례 목록만 나눠 넣은 것이며
대조 방식은 바꾸지 않았다. 앞의 두 실행은 CLI 명령 그대로다.

## T076 — E01 제거 뒤 Ubuntu 회귀와 재현 (2026-12-31)

기준: `0988696e1`에 E01 제거 변경을 더한 미커밋 작업 트리(`git_dirty: true`).

| 묶음(`runs/e01-removal-tests/`, Git 미추적) | 통과 | 실패 · 오류 · skip |
| --- | --- | --- |
| `tests/unit` | 847 | 0 · 0 · 0 |
| `tests/integration` 두 묶음 | 412 + 450 | 0 · 0 · 0 |
| `test_replay_pacing.py`(단독 실행) | 32 | 0 · 0 · 0 |
| 합계 | **1,741** | 0 · 0 · 0 |

- 앞의 세 묶음은 동시에, 시간에 민감한 재생 속도 시험은 따로 실행했다. 수집 목록 1,741개를 모두 실행했다.
- T061의 1,833개에서 94개가 없어지고 2개가 생겼다. 이름까지 대조했고 모두 [e01-inventory.md](e01-inventory.md) §7로 설명된다.
- 공식 사례 재검증(CLI 전체): **29개 MATCH, 차이 0**(`runs/casegen/revalidate-20261231T124530Z/`).

## T077 — E01 제거 뒤 Windows 전체 시험 (2026-12-31)

- 전체 실행(`runs/windows/20261231T124753.858316Z/`): 30개 중 **29개 통과, 1개 실패**. 443 s.
- 실패: `win_display.DisplayTest.test_connects_to_a_core_started_later`의 단절 띠 색 확인. 이 검사는 실제 화면을 캡처해 픽셀을 읽는데,
  캡처(`disconnected.png`)에 앱 대신 앞을 가린 다른 프로그램 창이 찍혔다. 같은 시험의 연결·단절 상태 문구 확인은 통과했다.
- `win_display.py`만 다시 실행(`runs/windows/20261231T125543.806507Z/`): 5개 중 4개 통과, 같은 시험이 같은 이유로 실패.
- 30개가 모두 통과한 `dff11f87d`와 비교해 `core/`, `visualization/`, `configs/`, `tests/windows/`의 차이는 주석 한 줄이다.
- 공식 사례 경로 7개 × 두 모드의 화면 갱신은 28.1–29.3 Hz(기준 20 Hz 이상), 명령 반영 최대 0.158 s(기준 0.5 s 이하).
- 사용자가 화면을 비운 뒤 `win_display.py`를 다시 실행(`runs/windows/20261231T132439.009389Z/`): **5개 모두 통과**.
- 판정: 30개 시험이 모두 한 번 이상 통과했다. 한 번의 실행에서 30개가 모두 통과한 것은 아니다. 시험 사이에 코드는 바꾸지 않았다.
