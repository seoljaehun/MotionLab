"""실행 CLI: ``python -m motionlab_core.run --config <path>`` (contracts/run-config-and-records.md).

종료 코드
- 0: 실행 완료. stdout에 기록 폴더 경로
- 1: 실행 중 실패·중단, 또는 기록 실패(``RECORD_WRITE_FAILED``). 기록 폴더가 있으면 그 안의 summary.csv에 남는다
- 2: 실행 전 설정 오류(``INVALID_CONFIG``·``INVALID_SCENE``). 기록 폴더를 만들지 않는다
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from .config import load_run_config
from .errors import CoreError, ErrorCode
from .recording import execute_run

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_CONFIG = 2

_CONFIG_CODES = {ErrorCode.INVALID_CONFIG, ErrorCode.INVALID_SCENE}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m motionlab_core.run", description="Run a MotionLab simulation from a config file.")
    parser.add_argument("--config", required=True, help="run config YAML (configs/runs/*.yaml)")
    args = parser.parse_args(argv)

    try:
        config = load_run_config(args.config)
        result = execute_run(config)
    except CoreError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_CONFIG if exc.code in _CONFIG_CODES else EXIT_FAILED
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return EXIT_FAILED

    if result.status != "completed":
        print(f"run {result.status}: {result.error_code}; records in {result.run_dir}", file=sys.stderr)
        return EXIT_FAILED
    print(result.run_dir)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
