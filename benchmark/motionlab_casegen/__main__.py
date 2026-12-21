"""``python -m motionlab_casegen <명령>`` (contracts/casegen-cli.md).

이 단계(tasks Phase 3)의 명령: ``env-check``, ``direct``, ``plan``, ``validate``. 검토 목록·승인·재검증 명령(``promote-review``,
``record-approval``, ``revalidate-catalog``, ``type-report``)은 다음 단계에서 더한다.

종료 코드: 0 정상(``validate``는 ``PASS``), 1 실패(``validate`` ``FAIL``, ``env-check`` 실패), 2 입력 오류, 3 ``UNRESOLVED``(``plan``),
4 예기치 않은 오류(판정 아님).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from .commands import DEFAULT_ASSETS, DEFAULT_ENV_CHECK, DEFAULT_RUNS, cmd_direct, cmd_env_check, cmd_plan, cmd_validate


def main(argv: Sequence[str] | None = None) -> int:
    args_list = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(prog="python -m motionlab_casegen", description="MotionLab Benchmark case generation tool")
    sub = parser.add_subparsers(dest="command", required=True)
    env = sub.add_parser("env-check", help="OMPL·MuJoCo·NumPy·Python 확인과 최소 탐색")
    env.add_argument("--output", default=str(DEFAULT_ENV_CHECK))
    for name, text in (("direct", "끝점 검증과 직접 연결 판정"), ("plan", "의도한 BLOCKED일 때 오프라인 탐색")):
        p = sub.add_parser(name, help=text)
        p.add_argument("candidate")
    val = sub.add_parser("validate", help="별도 실행 검증, 자산·검증 기록 작성")
    val.add_argument("candidate")
    val.add_argument("--assets-root", default=str(DEFAULT_ASSETS), help="공식 자산 위치(기본 benchmark/)")
    val.add_argument("--runs-dir", default=str(DEFAULT_RUNS), help="실행 기록 위치(기본 runs/casegen/)")
    try:
        args = parser.parse_args(args_list)
    except SystemExit as exc:
        return 2 if exc.code else 0
    record_argv = ["python", "-m", "motionlab_casegen", *args_list]
    if args.command == "env-check":
        return cmd_env_check(record_argv, output=args.output)
    if args.command == "direct":
        return cmd_direct(args.candidate, record_argv)
    if args.command == "plan":
        return cmd_plan(args.candidate, record_argv)
    return cmd_validate(args.candidate, record_argv, assets_root=args.assets_root, runs_dir=args.runs_dir)


if __name__ == "__main__":
    sys.exit(main())
