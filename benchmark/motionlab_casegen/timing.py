"""참조 시간표 (research R7, spec FR-015).

기존 규칙 ``constant_joint_speed``(``configs/validation/tolerances.yaml`` ``replay.max_joint_speed_rad_s``·``min_segment_s``)를 Core의
기존 시간표 함수 ``build_timetable``로 적용한다. 결과 ``times``는 참조 경로 파일에 저장한다.
"""

from __future__ import annotations

import math

import numpy as np

from motionlab_core import build_timetable
from motionlab_core.config import Tolerances
from motionlab_core.contracts import JointPath, TimetableRule

__all__ = ["check_times", "reference_rule", "reference_times"]


def reference_rule(tolerances: Tolerances) -> TimetableRule:
    return TimetableRule(tolerances.replay_max_joint_speed_rad_s, tolerances.replay_min_segment_s)


def reference_times(path: JointPath, tolerances: Tolerances) -> tuple[np.ndarray, TimetableRule]:
    """``path``에 ``times``가 없어야 한다(규칙으로 만든 시간표)."""
    if path.times is not None:
        raise ValueError("path already has times")
    rule = reference_rule(tolerances)
    timetable = build_timetable(path, rule)
    times = np.array(timetable.times, dtype=np.float64)
    check_times(times)
    return times, rule


def check_times(times: np.ndarray) -> None:
    """``times[0] = 0``, 유한, 엄격히 증가. 위반은 ``ValueError``."""
    t = np.asarray(times, dtype=np.float64)
    if t.ndim != 1 or len(t) < 2:
        raise ValueError("need at least two times")
    if not all(math.isfinite(v) for v in t):
        raise ValueError("times must be finite")
    if t[0] != 0.0:
        raise ValueError("first time must be 0")
    if not np.all(np.diff(t) > 0.0):
        raise ValueError("times must strictly increase")
