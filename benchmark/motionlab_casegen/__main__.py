"""``python -m motionlab_casegen <명령>`` (contracts/casegen-cli.md).

명령: ``env-check``, ``direct``, ``plan``, ``validate``(제작·검증), ``promote-review``, ``record-approval``, ``type-report``(검토와
사용자 결정, ``review.py``), ``revalidate-catalog``(공식 카탈로그 재검증, ``revalidate.py``).

종료 코드: 0 정상(``validate``는 ``PASS``, ``revalidate-catalog``는 일치), 1 실패(``validate`` ``FAIL``, ``env-check`` 실패,
``promote-review`` 조건 불충족, ``record-approval`` 승격 확인 실패, ``revalidate-catalog`` 불일치), 2 입력 오류, 3 ``UNRESOLVED``(``plan``),
4 예기치 않은 오류(판정 아님).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from .commands import DEFAULT_ASSETS, DEFAULT_ENV_CHECK, DEFAULT_RUNS, cmd_direct, cmd_env_check, cmd_plan, cmd_validate
from .revalidate import cmd_revalidate_catalog
from .review import DECISIONS, DEFAULT_SCOPE, cmd_promote_review, cmd_record_approval, cmd_type_report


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
    pro = sub.add_parser("promote-review", help="자동 검증을 통과한 사례를 검토 목록에 등록")
    pro.add_argument("case_folder", help="<assets>/cases/<type_id>/<case_id>")
    rec = sub.add_parser("record-approval", help="사용자 결정 기록, 승인이면 공식 카탈로그로 승격")
    rec.add_argument("case_folder", help="<assets>/cases/<type_id>/<case_id>")
    rec.add_argument("--decision", required=True, choices=DECISIONS)
    rec.add_argument("--quote", required=True, help="사용자 결정 원문")
    rec.add_argument("--decided-on", required=True, help="사용자 결정 시각 YYYY-MM-DDTHH:MM")
    rec.add_argument("--scope", default=DEFAULT_SCOPE)
    rec.add_argument("--exception", default=None, help="예외 승인 사유와 제한 내용(approved_kinematic_only)")
    rev = sub.add_parser("revalidate-catalog", help="공식 사례 전체 재검증과 저장 기록 대조")
    rev.add_argument("catalog")
    rev.add_argument("--runs-dir", default=str(DEFAULT_RUNS), help="결과·실행 기록 위치(기본 runs/casegen/)")
    rep = sub.add_parser("type-report", help="유형 검토 보고 작성")
    rep.add_argument("type_id")
    rep.add_argument("--assets-root", default=str(DEFAULT_ASSETS), help="자산 위치(기본 benchmark/)")
    rep.add_argument("--output", default=None, help="기본 <assets>/validation/<type_id>-review.md")
    rep.add_argument("--service-config", default="configs/service/review.yaml", help="보고에 적을 검토용 서비스 설정")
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
    if args.command == "validate":
        return cmd_validate(args.candidate, record_argv, assets_root=args.assets_root, runs_dir=args.runs_dir)
    if args.command == "promote-review":
        return cmd_promote_review(args.case_folder, record_argv)
    if args.command == "record-approval":
        return cmd_record_approval(args.case_folder, args.decision, args.quote, args.decided_on, record_argv,
                                   scope=args.scope, exception=args.exception)
    if args.command == "revalidate-catalog":
        return cmd_revalidate_catalog(args.catalog, record_argv, runs_dir=args.runs_dir)
    return cmd_type_report(args.type_id, record_argv, assets_root=args.assets_root, output=args.output,
                           service_config=args.service_config)


if __name__ == "__main__":
    sys.exit(main())
