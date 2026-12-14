# Contract: 실행 설정과 실행 기록

근거: spec FR-025–FR-029, Clarifications(요약 항상·시계열 선택, 성능 기준 없음), research R12, `docs/requirements.md NFR-002`.

## 실행 설정 (`configs/runs/*.yaml`)

알 수 없는 키, 중복 키, 타입 불일치, 범위 위반은 실행 전에 `INVALID_CONFIG`(CLI 종료 코드 2)다. 기본값이 있는 키만 생략할 수 있다.

| 키 | 타입 | 필수 | 기본값 | 의미 |
| --- | --- | --- | --- | --- |
| `scene` | 경로 | 예 | — | 장면 정의 파일 |
| `collision_policy` | 경로 | 예 | — | 충돌 정책 설정(`configs/collision/default.yaml`) |
| `output_dir` | 경로 | 예 | — | 기록 상위 폴더. 그 아래 `<RunId>/`를 만든다 |
| `steps` | 정수 ≥ 1 | 예 | — | 진행할 물리 step 수 |
| `actuator_targets` | 6 실수 [rad] | 아니오 | 장면 초기 관절 상태 | 실행 동안 유지할 목표 관절각 |
| `timeseries` | bool | 아니오 | `false` | step별 시계열 기록 여부 |
| `timeseries_every` | 정수 ≥ 1 | 아니오 | `1` | 시계열 기록 간격(step) |
| `seed` | 정수 | 아니오 | `0` | 기록용. 이 기능의 계산은 난수를 쓰지 않는다 |

## 기록 폴더 `<output_dir>/<RunId>/`

| 파일 | 언제 | 내용 |
| --- | --- | --- |
| `run.log` | 항상 | 사람이 읽는 진행·오류 로그 |
| `config.yaml` | 항상 | 실제 사용한 설정 사본 |
| `summary.csv` | 항상(실패·중단 포함) | 아래 요약 열, 1행 |
| `timeseries.csv` | `timeseries: true`일 때 | 아래 시계열 열 |

### summary.csv 열

| 열 | 단위·형식 |
| --- | --- |
| `run_id`, `status` | `status` ∈ `completed` · `failed` · `interrupted` |
| `error_code`, `error_message` | 실패·중단일 때 |
| `started_at_utc`, `ended_at_utc` | ISO 8601 |
| `python_version`, `platform`, `mujoco_version`, `numpy_version`, `scipy_version`, `pyyaml_version`, `psutil_version` | 문자열 |
| `git_commit`, `git_dirty` | 저장소 상태 |
| `model_id`, `menagerie_commit`, `scene_id`, `config_sha256`, `collision_policy_sha256` | 식별자 |
| `timestep_s`, `gravity_z`, `integrator`, `solver` | 실제 사용한 원본 물리 값 |
| `steps_requested`, `steps_completed`, `sim_time_end_s` | 시뮬레이션 시간 |
| `wall_time_s` | 실행 측정 시간(시뮬레이션 시간과 별개) |
| `cpu_user_s`, `cpu_system_s` | 프로세스 CPU 시간 |
| `rss_peak_mib`, `rss_end_mib` | 메모리 |
| `final_q1` … `final_q6` | 마지막 실제 관절각 [rad] |
| `resources_released` | `true`/`false`. 실행 스레드 종료, 기록 파일 핸들 닫힘, 시뮬레이션 데이터 해제가 모두 확인되면 `true`(spec SC-009). `summary.csv`는 다른 기록 파일을 닫은 뒤 마지막에 쓴다 |

성능 값은 기록만 하며 합격 기준이 아니다(spec FR-028).

### timeseries.csv 열

`step`, `sim_time_s`, `ref_q1` … `ref_q6`(목표 관절각), `q1` … `q6`(실제 관절각), `qd1` … `qd6`(관절 속도).

## 기록 실패

기록 폴더를 만들거나 쓰지 못하면 `RECORD_WRITE_FAILED`로 실행을 실패 처리하고 종료 코드 1을 반환한다. 성공으로 보고하지 않는다.

## pytest 세션 기록

`pytest --motionlab-record-dir=<dir>`로 실행하면 시험 세션 전체의 요약(위 요약 열 중 해당 항목과 시험 통과·실패 수)을
같은 형식으로 남긴다. 성능 기준선은 `baseline/core-foundation/`에 저장한다(spec SC-011).
