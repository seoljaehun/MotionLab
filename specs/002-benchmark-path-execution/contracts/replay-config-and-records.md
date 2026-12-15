# Contract: 경로 실행 설정과 기록

근거: spec FR-010, FR-019, FR-020, FR-027–FR-030, research R6, R7, R12, R13. 기록 방식의 바탕은
`specs/001-core-foundation/contracts/run-config-and-records.md`이며, 같은 항목은 다시 쓰지 않는다.

## 실행 설정 (`configs/replay/*.yaml`)

알 수 없는 키, 중복 키, 타입 불일치, 범위 위반은 실행 전에 `INVALID_CONFIG`(CLI 종료 코드 2)다.

| 키 | 타입 | 필수 | 기본값 | 의미 |
| --- | --- | --- | --- | --- |
| `path` | 경로 | 예 | — | 경로 파일. 장면은 경로 파일의 `scene`을 쓴다 |
| `mode` | `kinematic` · `physics` | 예 | — | 실행 모드 |
| `collision_policy` | 경로 | 예 | — | 1단계 충돌 정책 설정 |
| `tolerances` | 경로 | 예 | — | `configs/validation/tolerances.yaml`. `replay` 절에서 아래 물리 값의 기본값을 읽는다 |
| `output_dir` | 경로 | 예 | — | 기록 상위 폴더 |
| `timetable` | 표 | 경로에 `times`가 없으면 예 | — | `{rule: constant_joint_speed, max_joint_speed_rad_s, min_segment_s}` |
| `settle_s` | 실수 ≥ 0 | 아니오 | `tolerances.replay.settle_s` | 물리 기반 실행 마무리 구간 |
| `final_reach_tolerance_rad` | 실수 > 0 | 아니오 | `tolerances.replay.final_reach_tolerance_rad` | 물리 합격 허용차 |
| `record_every_steps` | 정수 ≥ 1 | 아니오 | `10` | 물리 기록 간격 |
| `samples` | bool | 아니오 | `true` | 기구학적 재생 `samples.csv` 기록 여부 |
| `timeseries` | bool | 아니오 | `true` | 물리 기반 실행 `timeseries.csv` 기록 여부 |
| `seed` | 정수 | 아니오 | `0` | 기록용. 난수를 쓰지 않는다 |

## `configs/validation/tolerances.yaml`에 더할 절 (값은 research R13 확정 값, 2026-12-14 승인)

```yaml
replay:
  final_reach_tolerance_rad: <승인 값>   # 관절별 최대 절대 오차
  settle_s: <승인 값>
  max_joint_speed_rad_s: <승인 값>       # 시간표 규칙 기본값(시험 설정이 참조)
  min_segment_s: <승인 값>
  min_clearance_m: <승인 값>          # 정상 후보의 기준 거리(고정 쌍 2개 제외, research R13). Core 실행 판정에는 쓰지 않음
```

## 기록 폴더 `<output_dir>/<RunId>/`

1단계 파일(`run.log`, `config.yaml`, `summary.csv`)에 더해:

| 파일 | 언제 | 내용 |
| --- | --- | --- |
| `path.yaml` | 항상 | 실제 사용한 경로 파일 사본 |
| `timetable.csv` | 항상 | `index`, `time_s`, `q1`…`q6`, `source`, `rule`, `max_joint_speed_rad_s`, `min_segment_s` |
| `samples.csv` | 기구학, `samples: true` | `index`, `segment`, `s`, `path_time_s`, `q1`…`q6`, `tcp_x/y/z`, `tcp_qw/qx/qy/qz`, `verdict`, `min_distance_m`, `min_pair`, `violations`(`geom1|geom2|category|distance;…`) |
| `timeseries.csv` | 물리, `timeseries: true` | `step`, `sim_time_s`, `ref_q1`…`ref_q6`, `q1`…`q6`, `qd1`…`qd6`, `err_q1`…`err_q6`, `ref_tcp_x/y/z`, `ref_tcp_qw/qx/qy/qz`, `tcp_x/y/z`, `tcp_qw/qx/qy/qz`, `tcp_pos_err_m`, `tcp_rot_err_rad` |
| `contacts.csv` | 물리, 항상(빈 파일 가능) | `step`, `sim_time_s`, `geom1`, `geom2`, `category`, `distance_m`, `pos_x/y/z`, `force_x/y/z` |

### summary.csv 열 (1단계 열에 더함)

| 열 | 내용 |
| --- | --- |
| `status` | `completed` · `failed` · `interrupted` · `stopped` |
| `mode`, `path_id`, `path_sha256`, `path_kind`, `path_basis`, `path_source_case`, `path_approved_by`, `path_approved_on` | 경로 식별과 출처 |
| `benchmark_trace_ref` | 경로 출처의 `trace_ref`(`<파일 경로>#<case_id>`) 그대로. 없으면 빈 값(spec FR-027). Core는 추적 파일을 읽지 않는다 |
| `timetable_source`, `timetable_rule`, `max_joint_speed_rad_s`, `min_segment_s`, `path_duration_s` | 시간표 |
| `stop_reason` | `stopped`일 때 |
| `verdict`, `first_invalid_index`, `first_invalid_path_time_s`, `invalid_count`, `sample_count` | 기구학 판정 |
| `acceptance`, `acceptance_reasons`, `final_error_max_rad`, `final_reach_tolerance_rad`, `settle_s`, `forbidden_contact_count`, `max_joint_error_rad`, `max_tcp_pos_err_m`, `max_tcp_rot_err_rad` | 물리 판정과 추종 요약 |

1단계의 `steps_requested`·`steps_completed`·`sim_time_end_s`(시뮬레이션 시간)와 `wall_time_s`(실행 측정 시간)를 그대로 쓴다(spec FR-028).
기구학적 재생은 물리 step을 진행하지 않으므로 `steps_*`는 0이고 `sim_time_end_s`는 시작 시각과 같다.
