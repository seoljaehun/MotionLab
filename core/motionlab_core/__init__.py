"""MotionLab Core: UR5e 원본 모델 기반 시뮬레이션·기구학·동역학·충돌 판정.

공개 API는 specs/001-core-foundation/contracts/core-api.md와
specs/002-benchmark-path-execution/contracts/replay-api.md가 정본이다. 여기에 없는 이름은 내부용이다.
"""

from . import contracts as _contracts
from .contracts import *  # noqa: F403 - 데이터 타입은 contracts.__all__ 그대로 공개
from .collision import CollisionChecker
from .dynamics import Dynamics
from .errors import CoreError, ErrorCode
from .kinematics import Kinematics
from .paths import build_timetable, load_path, reference_at, validate_path
from .replay import PathExecution
from .scene import Scene, load_scene
from .simulation import Simulation

__all__ = [
    "CollisionChecker",
    "CoreError",
    "Dynamics",
    "ErrorCode",
    "Kinematics",
    "PathExecution",
    "Scene",
    "Simulation",
    "build_timetable",
    "load_path",
    "load_scene",
    "reference_at",
    "validate_path",
]
__all__ += _contracts.__all__
