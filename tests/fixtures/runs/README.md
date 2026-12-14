# 실행 설정 시험 fixture (T048)

형식은 `specs/001-core-foundation/contracts/run-config-and-records.md §실행 설정`을 따른다. 상대 경로는 설정 파일이 있는 폴더 기준이다.

- `valid.yaml`: 필수 키만. 기본값 확인용.
- `valid_full.yaml`: 모든 키.
- `invalid_*.yaml`: `INVALID_CONFIG`여야 하는 설정(알 수 없는 키, 중복 키, `output_dir` 없음, `steps: 0`, 목표 관절각이 원본 `ctrlrange` 밖).

여기 설정은 읽기 시험(`tests/unit/test_run_config.py`)에만 쓴다. 실제로 실행하는 시험은 `tmp_path`에 설정을 따로 써서 `output_dir`을 시험 폴더로 둔다.
