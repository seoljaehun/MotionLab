# E01 참조 조사 (T003)

- 조사일: 2026-12-21 (KST). 기준 커밋: `a929465a3d660fbe6593c8657d2da27cd120f0aa` (`005-benchmark-case-generation`).
- 근거: research R13, spec FR-034–FR-037.
- 검색 명령(추적 파일만):
  - `git grep -nI -E 'e01_v6|E01|motionlab_benchmark'`
  - `git grep -nI -E '\b(DEV|EDGE|NEAR|INVALID)-[A-Z0-9]'`
  - 보조: `git grep -nI -E '"case/|case/[A-Z]'`, `git grep -nI -l 'benchmark' -- tests`
- 갈래: **활성**(활성 실행 참조, 교체), **과거**(과거 증거, 보존·비활성 표시), **측정**(측정 재현 도구, 보존), **범위 밖**(docflow·Spec Kit 문서 등 이 기능이 고치지 않는 것).
- "처리 결과" 칸은 해당 task(Phase 6 등)를 끝낼 때 채운다.

## 1. 활성 실행 참조 (교체)

| 파일·줄 | 내용 | 처리 방법 | 처리 결과 |
| --- | --- | --- | --- |
| `configs/service/default.yaml:8-11` | `benchmark:` 절 — `e01_v6/cases.yaml`, `revalidation.csv`, `paths` | 새 공식 카탈로그 설정으로 교체(R11·R12) | T013: `catalog`·`review`·`show_review` 절로 교체(빈 공식 카탈로그). 검토용 `configs/service/review.yaml` 추가 |
| `core/motionlab_core/service/config.py:21,28,45,77-109` | `benchmark` 절 키 `cases`·`revalidation`·`paths` 해석 | 새 카탈로그 설정 키로 교체 | T012: `BenchmarkConfig(catalog, review, show_review)`. 이전 키는 `INVALID_CONFIG`로 거부 |
| `core/motionlab_core/service/catalog.py:118-120,205-250` | `_benchmark_entries`, `_revalidation`, `_benchmark_entry` — E01 사례·재검증 CSV 읽기 | 새 카탈로그 로더로 교체(R11) | T012: E01 읽기 함수 삭제, `motionlab_core.benchmark_catalog.load_benchmark_catalog` 사용 |
| `core/motionlab_core/service/catalog.py:3` | 독스트링 "`motionlab_benchmark`를 import하지 않는다" | 의존 경계 설명이므로 유지 여부를 교체 때 판단(검사 문자열 `e01_v6`·ID 접두어 없음) | T012: 유지(의존 경계 설명, E01 사례·경로 참조 아님) |
| `visualization/motionlab_viewer/presenter.py:366-377` | E01 필드 표시(`comparison`, `reason_code`, `reason`, `uses`, `q_start`, `q_goal`) | 새 카탈로그 필드 표시로 교체(R12) | T015: 사례 필드(승인 상태·설명·의도·기대 직접 판정·`start_q`·`reference_goal_q`) 표시로 교체 |
| `tests/unit/test_viewer_presenter.py:341-346` | 위 E01 필드 형식의 Benchmark 항목 표시 시험 | 새 필드 형식으로 교체, 검증 의도 유지 | T015: 시험 카탈로그 형식의 유형·사례 표시 시험으로 교체(같은 의도: 일반·사례·오류 항목 구분) |
| `tests/integration/test_replay_benchmark_paths.py:9,15` | `motionlab_benchmark.clearance` import, `benchmark/e01_v6` 경로 입력 | 새 공식 자산 또는 `tests/fixtures/` 독립 입력 | T057: 공식 참조 경로 29개. 과거 도구 import 제거. §6 |
| `tests/integration/test_replay_benchmark_collision.py:26,49` | `benchmark/e01_v6/paths`의 `expected_collision` 경로 입력 | 같음 | T057: 막힌 공식 직접 경로 26개 + `kin_base_hit.yaml`. §6 |
| `tests/integration/test_replay_physics.py:235` | `benchmark/e01_v6/paths/dev-free-long-simple-direct.yaml` | 같음 | T057: `open-space/long-move`의 `direct.yaml` |
| `tests/integration/test_replay_records.py:80-84` | `edge-hit-obs-simple-direct.yaml`, `EDGE-HIT-OBS-simple`, trace_ref 기대값 | 같음 | T057: `single-obstacle/box-side-detour`의 `direct.yaml` |
| `tests/unit/test_replay_contracts.py:185,193-207` | `DEV-CASE`, `EDGE-HIT-OBS-simple`, `benchmark/e01_v6/revalidation.csv#...` 출처 문자열 | 새 출처 표기(R10) 예시로 교체, 오류 판정 의도 유지 | T005: 출처 kind 집합에 `benchmark_generated` 추가만 함. E01 출처 문자열 예시 교체는 Phase 6(E01 교체 task). T057: 특정 자산과 무관한 예시 이름으로 교체 |
| `tests/unit/test_service_config.py:26,35-90` | 이전 `benchmark` 설정 키(`cases`·`revalidation`·`paths`)와 기본 설정의 파일 존재 확인 | 새 설정 키로 교체(R13) | T012: 새 키 형식으로 교체(정상 수락, 이전 키·잘못된 값 거부, 검토 목록 생략 가능) |
| `tests/unit/test_service_catalog.py:32-136` | 기본 설정의 E01 사례 36개, 재검증 CSV 대조, 오류 사례 | 새 카탈로그 기준으로 교체(R13) | T012: 시험 카탈로그 기준으로 교체(항목·경로 묶음·오류 표시, 기본 설정은 빈 공식 카탈로그) |
| `tests/unit/test_viewer_connection.py:18,104,178` | 프로토콜 1 고정(`welcome`·`hello`), 2를 불일치로 판정 | 프로토콜 2 기준으로 교체(R12·R13) | T015: 프로토콜 2 기준. 불일치 시험은 프로토콜 1 클라이언트로 판정 |
| `tests/integration/test_service_commands.py:66-68` | `case/DEV-OBS-MULTI-simple` 선택 (**R13 표에 없던 추가 발견**) | 새 공식 사례 키 또는 독립 입력 | T012: 시험 카탈로그 사례 `case/single-obstacle/arc-detour` |
| `tests/integration/test_service_cli.py:26` | 설정에서 `benchmark` 절 삭제(키 이름 의존) (**추가 발견**) | 새 설정 키에 맞춤 | 변경 불필요(절 전체를 지우므로 키 이름에 기대지 않음) |
| `tests/integration/test_service_disconnect.py:37`, `test_service_runs.py:50` | `replace(config, benchmark=None)` (**추가 발견**) | 설정 필드 이름이 바뀌면 맞춤 | 변경 불필요(`benchmark=None` 그대로 유효) |
| `tests/windows/win_execution.py:15,222,242` | `e01_v6/paths` 승인 범위 주석, `case/DEV-OBS-BOX-simple` | 새 공식 사례로 교체 | T016: Windows 시험 설정 `tests/windows/service.yaml`의 시험 카탈로그 경로·사례로 교체. T058: 경로 비교 시험은 공식 사례 7개로 교체. §6 |
| `tests/windows/win_display.py:17` | `case/DEV-OBS-MULTI-simple` (**추가 발견**) | 새 공식 사례로 교체 | T016: `case/single-obstacle/arc-detour` |
| `tests/windows/win_editing.py:14` | `case/DEV-OBS-MULTI-simple` (**추가 발견**) | 새 공식 사례로 교체 | T016: `case/single-obstacle/arc-detour`, 시작·목표 자세는 `start_q`·`reference_goal_q` |
| `tests/windows/run.py:110-114` | 서비스 설정의 `benchmark` 절 경로를 Windows용으로 바꿔 씀 (**추가 발견**) | 새 설정 키에 맞춤 | T016: `catalog`·`review` 필드. 기본 설정을 `tests/windows/service.yaml`로 바꿈. 추가 발견: `win_connection.py:24`·`win_refresh.py:7`의 E01 경로 ID도 시험 카탈로그 경로로 교체 |
| `tests/unit/test_paths.py:95-96` + `tests/fixtures/paths/invalid_trace_ref_missing.yaml:11`, `invalid_trace_ref_case_mismatch.yaml:11-12` | 활성 경로 형식 시험이 E01 ID·`e01_v6` 출처 문자열을 담은 fixture를 씀 (**R13과 다름**: R13은 `invalid_trace_ref_case_mismatch.yaml`을 과거 증거로 분류) | 활성으로 확정, 새 출처 표기로 교체(아래 "확인 필요" 1) | 2026-12-22 교체: 두 fixture를 `benchmark_generated`·`single-obstacle/box-side-detour`로, 불일치 쪽 `trace_ref`는 `cylinder-detour`를 가리킴. 기대 오류(`INVALID_PATH`, `provenance.trace_ref`) 그대로. 예전 `#` 형식의 두 거부는 `test_replay_contracts.py`가 계속 시험 |
| 경로 형식 계약 예시의 Benchmark 위치 (`specs/002-benchmark-path-execution/contracts/replay-api.md`) | R13 활성 표 항목. 이전 기능 폴더라 직접 고치지 않음 | 이 기능의 계약(`contracts/`)에 새 위치를 적고 plan §이전 단계 계약 변경 표로 안내(T018) | T018: plan §이전 단계 계약 변경 표로 안내. 이전 기능 폴더는 고치지 않음 |

## 2. 과거 증거 (보존, 비활성 표시)

| 대상 | 내용 | 처리 방법 | 처리 결과 |
| --- | --- | --- | --- |
| `benchmark/e01_v6/` 전체 | 변환 사례·장면·경로·재검증 CSV·source | 내용 변경 없음. `benchmark/e01_v6/README.md`(신규) 추가 | T059: README 추가. T060: 기존 파일 SHA-256 변경 0 |
| `benchmark/motionlab_benchmark/` | 변환·재검증·여유 거리 도구 | 내용 변경 없음 | T060: SHA-256 변경 0 |
| `benchmark/README.md` | 현재 없음 | 신규 작성 시 "과거 증거, 공식 실행에 쓰지 않음" 표시 | T059: 작성(공식 사용 안내, 과거 증거 위치) |
| `tests/unit/test_benchmark_clearance.py`, `test_benchmark_convert.py`, `test_benchmark_source.py` | 과거 도구 시험 | 보존 | 보존(변경 없음) |
| `tests/integration/test_benchmark_artifacts.py`, `test_benchmark_revalidate.py`, `test_benchmark_source_real.py` | 과거 도구·자산 시험 | 보존 | 보존(변경 없음) |
| `tests/_benchmark_fixture.py`, `tests/fixtures/benchmark/` | 과거 도구 시험 전용 합성 입력(`DEV-FIX-*`, `EDGE-HIT-OBS-fixture`, `NEAR-CONTACT-SELF-fixture`) (**R13 표에 없던 추가 분류**) | 보존(과거 도구 시험만 사용) | 보존(변경 없음) |

## 3. 측정 재현 도구 (보존)

| 대상 | 내용 | 처리 방법 | 처리 결과 |
| --- | --- | --- | --- |
| `tests/perf/compare.py:56-57,149-150,207` | E01 장면·`revalidate` 고정 입력 | 내용 변경 없음 | 보존(변경 없음) |
| `tests/perf/prepare.py:55` | `benchmark/e01_v6/paths` 고정 입력 | 내용 변경 없음 | 보존(변경 없음) |
| `tests/perf/README.md` | 현재 E01 표시 없음 | "E01 고정 입력, 공식 실행 참조 아님" 표시 추가 | T059: "고정 입력" 절 추가 |
| `tests/perf/common.py:54` | `PYTHONPATH`에 `benchmark` 포함 | 내용 변경 없음 | 보존(변경 없음) |

## 4. 경계 시험 (유지)

| 대상 | 내용 | 처리 방법 | 처리 결과 |
| --- | --- | --- | --- |
| `tests/unit/test_dependency_direction.py:3-56` | Core가 `motionlab_benchmark`를 import하지 않음을 확인 | 유지. 새 제작 도구 패키지에 대한 같은 경계 검사 추가는 R3 해당 task에서 판단. FR-037 검사 문자열(`e01_v6`·ID 접두어)은 없음 | T014에서 제작 도구·OMPL 검사 추가. Phase 6에서는 변경 없음 |

## 5. 범위 밖 (이 기능에서 고치지 않음)

| 대상 | 이유 |
| --- | --- |
| `docs/decisions.md:43-44`, `docs/requirements.md:21`, `docs/roadmap.md:5,14,17,22,26` | docflow 문서. 고칠 필요가 생기면 docflow 수정 안내로 보고 |
| `.specify/memory/constitution.md:27` | 헌법. E01 원본 보존 원칙 |
| `specs/001`–`004`, `kickoff/` | 이전 단계 기록(과거 증거) |

## 6. 시험 교체 전후 대응 (T057, T058, spec FR-036)

| 시험 | 검증 의도·기준 | 바꾸기 전 입력 | 바꾼 뒤 입력 | 기준 변화 |
| --- | --- | --- | --- | --- |
| `test_replay_benchmark_paths.py` | 승인 정상 경로가 두 모드에서 합격, 장애물 배치 3종 이상, 재생 최소 거리가 기록과 정확히 같고 0.02 m 이상, 미승인·비정상 경로 제외 | E01 승인 경로 6개 | 공식 참조 경로 29개 | 물리 합격 기준은 같음. 최소 거리의 비교 대상만 바뀜(아래) |
| `test_replay_benchmark_collision.py` | 기대 충돌 경로가 `INVALID`이고 첫 위반이 기대 범주(obstacle·self·floor·base) | E01 기대 충돌 경로 8개, 원본 기대 범주 | 막힌 공식 직접 경로 26개(기대 범주는 `types.yaml`의 의도)와 `kin_base_hit.yaml`(base) | 같음. 네 범주가 모두 있는지 보는 시험을 더함 |
| `test_replay_physics.py` | 물리 실행의 모든 step에서 Pose 오차와 기록 일치 | `dev-free-long-simple-direct` | `open-space/long-move` 직접 경로 | 같음 |
| `test_replay_records.py` | 사례 ID·출처·`INVALID` 기록 | `EDGE-HIT-OBS-simple` | `single-obstacle/box-side-detour` 직접 경로 | 같음 |
| `test_replay_contracts.py` | 출처 표기 규칙의 수락·거부 | E01 이름의 문자열 | 자산과 무관한 예시 문자열 | 같음 |
| `win_execution.py` 경로 비교 | 화면 실행 결과 = headless, 갱신 속도, 실시간 비율 | (E01 승인 경로 7개 → T016 시험 카탈로그 6개) | 공식 사례 7개: 자유 직접 3, 회피 참조 3, 기대 충돌 직접 1 | 같음. 나머지 시험은 시험 카탈로그 유지 |

- **최소 거리 비교**: E01의 `approval.min_distance_m`은 재생과 같은 표본의 값이었다. 공식 사례의 값은 더 촘촘한 표본의 최솟값이라 재생 값보다
  조금 작을 수 있다. 그래서 같은 표본의 값인 `validation.yaml`의 `checks.core.min_distance_m`과 완전 일치로 비교한다(29개 모두 같음).
  허용차를 새로 만들지 않았다.
- **base 범주**: 공식 유형의 의도에는 베이스 충돌이 없어 독립 입력을 추가했다. 기대 근거는 `tests/fixtures/paths/README.md`에 있다.
- **자동 확인**: `tests/unit/test_e01_active_refs.py`가 활성 범위의 E01 이름·경로 0건과 보존 파일 해시를 확인한다.

## 7. E01 자산 제거 (T070–T075, 2026-12-31, `docs/decisions.md DEC-006`)

위 §2·§3의 "보존"은 제거 결정 전의 처리다. 지금 상태는 이 절이 정본이다.

**제거 전 확인 (T070)** — 기준 커밋 `0988696e1`
- `tests/unit/test_e01_active_refs.py` 9개 통과. 활성 참조 0건.
- 커밋 `deb9bfbef`의 `benchmark/e01_v6/`·`benchmark/motionlab_benchmark/` 파일 59개가 `e01-preserved.sha256`과 모두 같다. 이 커밋은
  `origin/main`에 있다. 제거한 시험과 시험 입력은 `0988696e1`에 있다.
- 복원 예: `git restore --source=deb9bfbef -- benchmark/e01_v6 benchmark/motionlab_benchmark`

**제거한 파일 (T073)** — 78개. 모두 Git이 추적하던 파일이고 미커밋 변경은 없었다.

**제거·이전한 시험 (T071)** — 1,833개 → 1,741개. 94개가 없어지고 2개가 새로 생겼다.

| 파일 | 없어진 수 | 처리와 이유 |
| --- | --- | --- |
| `tests/integration/test_benchmark_artifacts.py` | 9 | 제거. E01 변환 기록의 형식·완전성 시험 |
| `tests/integration/test_benchmark_revalidate.py` | 30 | 제거. E01 비교 규칙 시험. 거쳐 가는 Core 동작(표본 한도, 관절 한계, 충돌 판정)은 `test_collision_interval.py`, `test_collision_state.py`, `test_kinematics.py`가 확인한다 |
| `tests/integration/test_benchmark_source_real.py` | 2 | 제거. E01 원본 대조 |
| `tests/unit/test_benchmark_convert.py`, `test_benchmark_source.py` | 36 | 제거. E01 판독·변환 도구 시험 |
| `tests/unit/test_benchmark_clearance.py` | 6 | 고정 형상쌍 거리 2개는 `tests/unit/test_collision_fixed_pairs.py`로 이전(기대값·허용차·seed 같음). 나머지 4개는 제거한 여유 거리 함수의 시험. 지금 쓰는 제작 도구의 같은 계산은 `test_casegen_records.py`가 확인한다 |
| `tests/unit/test_e01_active_refs.py` | 9 | 제거. 보존 해시와 활성 참조 시험. 아래 검색으로 대신한다 |
| `tests/unit/test_dependency_direction.py` | 2 | 제거한 패키지의 import 검사. 제작 도구·OMPL 분리 검사는 유지 |

**측정 도구 (T072)** — `tests/perf/`의 입력을 공식 사례로 바꿨다.

| 갈래 | 새 입력 | 표본 수 / 물리 step 수 |
| --- | --- | --- |
| 장애물 없음 | `open-space/long-move` 참조 경로 | 423 / 3,107 |
| 상자 우회 | `single-obstacle/box-side-detour` 참조 경로 | 405 / 3,014 |
| 원기둥 우회 | `single-obstacle/cylinder-detour` 참조 경로 | 357 / 2,775 |
| 기대 충돌 | `single-obstacle/box-side-detour` 직접 경로 | 315 / 없음 |

- 작업량은 경로 파일에서 계산했다(식은 `bench.py`). 같은 식이 이전 입력의 값도 재현한다. 실제 실행 11개 조건과 모두 같다.
- `0988696e1`과 작업 트리의 비교(`runs/perf/20261231T123437Z-official-inputs/`): 진단 차이 0, 재생 11개 조건 차이 0. 공식 사례 재검증
  비교는 양쪽 모두 29개 `MATCH`, 차이 0.

**전체 검색 (T075)** — quickstart §5의 `git grep`을 `benchmark/`, `configs/`, `core/`, `visualization/`, `tests/`에 실행해 0건. 새 파일도 포함했다.

## 8. 로컬 E01 기록 정리 (2026-12-31, 사용자 결정)

E01은 과거 문서의 언급과 제거 사실만 남기고 데이터는 지운다.

| 삭제한 것 | 양 |
| --- | --- |
| 1~3단계 실행 기록 `runs/service/` | 604개 |
| 1~3단계 Windows 시험 기록 `runs/windows/` | 41개 |
| `runs/phase-8-kinematic/`, `runs/phase-8-t047.SipbTG/`, `runs/20261214T103044Z-858d8f/`, `runs/replay/`, `runs/phase-6-tests/`, `runs/phase-7-tests/` | 전부 |
| `runs/perf/`의 E01 원본 JSON 사본 | 폴더 3개, 75개 파일 |
| `runs/perf/20261231T123437Z-official-inputs/`(§7 T072의 비교 기록) | 전부 |
| `validation/e01-preserved.sha256` | 해시 목록. 파일은 커밋 `deb9bfbef`에 그대로 있다 |

- 모두 Git이 추적하지 않는 로컬 기록이다(해시 목록 제외). 이전 단계 문서에 적힌 위 경로는 더 열 수 없고, 결과는 그 문서에 남아 있다.
  지운 파일로 가던 링크는 일반 글자로 바꿨다.
- 저장소 밖 E01 원본은 바꾸지 않았다(`docs/requirements.md CON-004`).
- 4단계 측정 기록(`runs/perf/`의 나머지, `experiment/core-optimization/`)에는 E01 사본이 남아 있었다. 공식 사례로 4단계를 다시 측정한 뒤
  2027-01-01에 함께 지웠다([4단계 완료 보고](../../004-core-optimization/validation/completion-report.md) 머리말).

## 확인 필요 (해당 task에서 처리)

1. `tests/unit/test_paths.py`의 `invalid_trace_ref_*` 시험은 활성 경로 형식 시험이지만 fixture에 E01 ID와 `benchmark/e01_v6/...` 출처
   문자열이 있다. R13은 `invalid_trace_ref_case_mismatch.yaml`을 과거 증거로 분류했고 `invalid_trace_ref_missing.yaml`은 표에 없다.
   FR-037 검사 범위(R13: 과거 증거·측정 재현 갈래가 아닌 `tests/` 파일)를 그대로 적용하면, 과거 증거로 남길 경우 검사에서 이 fixture를
   명시적으로 빼야 하고, 활성으로 볼 경우 새 출처 표기로 바꿔야 한다. 추천: 활성으로 보고 새 출처 표기(R10) 예시로 바꾼다(시험
   의도 — 없는 참조·사례 불일치 거부 — 유지). E01 교체 task(Phase 6) 착수 전에 확정한다.
   **확정(2026-12-22, 사용자)**: "A. 새 출처 표기로 교체해줘." 추천안대로 활성으로 보고 교체했다. R13 표도 맞췄다.
2. 추가 발견 항목(`test_service_commands.py`, `test_service_cli.py`, `test_service_disconnect.py`, `test_service_runs.py`,
   `win_display.py`, `win_editing.py`, `tests/windows/run.py`)은 R13의 "과거 증거·측정 재현 갈래에 들지 않는 `tests/` 파일"
   정의에 이미 포함되므로 설계 변경 없이 활성 갈래로 처리한다.
