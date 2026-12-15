# Contract: Benchmark 변환·재검증 파일

필드 의미는 [data-model.md](../data-model.md) §Benchmark 추적 기록이 정본이다. 규칙의 근거는 research R1–R3, R5, R15.

## 위치

```text
benchmark/
├── motionlab_benchmark/          # 판독·변환·재검증 코드 (core에 의존, core는 이 패키지를 import하지 않음)
└── e01_v6/
    ├── source.yaml               # SourceDataset
    ├── cases.yaml                # ConvertedCase 목록 (36개: DEV 20 + 기능 16)
    ├── scenes/<name>.yaml        # 변환한 장면 정의 (001 scene-schema 형식)
    ├── paths/<path_id>.yaml      # 검증용 경로 (path-format.md)
    ├── revalidation.csv          # RevalidationRecord, 사례당 1행
    └── revalidation-report.md    # 불일치·제외·미완료 목록과 사유 (사용자 보고용)
```

## `source.yaml`

```yaml
dataset_id: E1-fixture-v6.0
manifest_path: ../robot-control-playground/experiment/E01/compound-self-obstacle-independent-replacement/U0-U8-20261122-01/dataset-manifest.v6.lock.json
manifest_sha256: 94b5543317f76210e8542416c3ed39659ed6adf3239f5db6d9e9d9ca01be9b6b
manifest_schema: E1-fixture-manifest-revised-core/1
projection_rule: e01-public/1        # research R1의 공개 필드 목록
selection: {performance_split: DEV, functional: all}
```

`manifest_path`는 저장소 루트 기준 상대 경로다. 판독 실패는 두 수준이다(research R1).

| 경우 | 처리 |
| --- | --- |
| `selection.performance_split` 값이 `DEV` 이외 | 원본 파일을 열기 전에 종료 코드 2로 끝낸다. 출력 파일을 쓰거나 바꾸지 않는다 |
| manifest 파일 없음, manifest SHA-256 불일치 | 어떤 사례도 변환하지 않고 종료 코드 2로 끝낸다. 출력 파일을 쓰거나 바꾸지 않는다 |
| 개별 원본 파일 없음 | 그 사례만 `EXCLUDED`(`SOURCE_MISSING`), 나머지 계속 |
| 개별 원본 파일 SHA-256이 manifest 값과 다름 | 그 사례만 `EXCLUDED`(`SOURCE_HASH_MISMATCH`), 나머지 계속 |
| 사례 유형에 필요한 장면·관절 상태·기대 결과 누락 | 그 사례만 `EXCLUDED`(`MISSING_REQUIRED_FIELD`). 누락 필드와 원본 식별자를 기록하고 나머지 계속 |
| Core 장면 형식 위반 또는 숫자로 변환할 수 없는 관절값 | 그 사례만 `EXCLUDED`(`INVALID_SCENE` 또는 `INVALID_JOINT_VALUE`). 문제 필드와 원본 식별자를 기록하고 나머지 계속 |

제외한 사례도 `cases.yaml`과 `revalidation.csv`에 행을 남긴다(spec SC-002).
기존 장면 파일의 형식 오류를 재검증에서 발견하면 `revalidation.csv`에 `EXCLUDED`를 기록한다.

## 변환 도구

```bash
PYTHONPATH=core:benchmark python -m motionlab_benchmark.convert --source benchmark/e01_v6/source.yaml   # cases.yaml, scenes/ 생성
PYTHONPATH=core:benchmark python -m motionlab_benchmark.revalidate --cases benchmark/e01_v6/cases.yaml --output-dir runs
    # revalidation.csv, revalidation-report.md 갱신, 1단계 형식 기록 폴더(<RunId>/)도 남김
```

- 변환은 원본 파일을 읽기만 한다. 실행 전후 원본 파일 SHA-256을 비교해 결과를 `revalidation-report.md`에 적는다(spec SC-003).
- 변환 결과(`cases.yaml`, `scenes/`)와 재검증 결과는 커밋한다. 원본 저장소가 없어도 재검증·재생 시험은 커밋한 파일로 돈다(research R15).
- 재검증 결과는 기대값이 아니다. 시험은 `revalidation.csv`의 판정을 기대값으로 쓰지 않고, `original_expectation`(원본)과 비교만 한다(헌법 III).

## `revalidation.csv` 열

`case_id`, `kind`, `original_type`, `source_dataset`, `source_sha256`, `core_model_id`, `core_scene_id`, `collision_policy_version`, `collision_policy_sha256`,
`scene_schema`, `start_verdict`, `start_error_code`, `goal_verdict`, `goal_error_code`, `direct_verdict`, `direct_first_invalid_s`,
`direct_first_invalid_category`, `extra_verdicts`, `comparison`, `reason_code`, `reason`, `difference`, `uses`, `run_id`.
