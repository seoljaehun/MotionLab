"""MotionLab 공식 Benchmark 사례 제작·검증 도구 (specs/005-benchmark-case-generation).

오프라인 제작 전용 패키지다. Core·서비스·Viewer는 이 패키지를 import하지 않는다(research R3). OMPL을 import하는 곳은
``planning`` 모듈 하나뿐이고, 탐색 시도는 그 모듈을 새 Python 프로세스로 실행한다(research R2·R5).

명령은 ``contracts/casegen-cli.md``가 정본이다::

    PYTHONPATH=core:benchmark python -m motionlab_casegen <명령> [인자]
"""
