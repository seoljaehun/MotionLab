"""결정적 단순 정리 (research R5, spec FR-010).

waypoint ``i``에서 가장 먼 ``j``부터 ``i + 1``까지 직접 연결을 시도해 처음 통과하는 ``j``로 건너뛴다(앞에서부터, 중간 waypoint 제거만,
새 점 추가 없음). 난수를 쓰지 않으므로 같은 입력이면 같은 결과다. 이웃 waypoint 사이 연결은 원래 경로의 구간이므로 검사하지 않고
남긴다(원래 경로가 이미 검증을 통과했다). 정리 결과는 다시 전체 검증을 통과할 때만 쓰고, 정리 전 경로를 함께 보존한다.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

__all__ = ["choose_reference", "shortcut"]


def shortcut(waypoints: Any, connect_ok: Callable[[np.ndarray, np.ndarray], bool]) -> np.ndarray:
    wps = np.array(waypoints, dtype=np.float64, copy=True)
    last = len(wps) - 1
    keep = [0]
    i = 0
    while i < last:
        nxt = i + 1
        for j in range(last, i + 1, -1):
            if connect_ok(wps[i], wps[j]):
                nxt = j
                break
        keep.append(nxt)
        i = nxt
    return wps[keep]


def choose_reference(
    raw: Any, simplified: Any, verify: Callable[[np.ndarray], tuple[bool, str]]
) -> tuple[np.ndarray, bool, str | None]:
    """``(참조 후보, 정리 결과 사용 여부, 정리 결과 실패 내용)``. 정리 결과가 검증에 실패하면 정리 전 경로를 쓴다."""
    simplified = np.asarray(simplified, dtype=np.float64)
    ok, detail = verify(simplified)
    if ok:
        return simplified, True, None
    return np.asarray(raw, dtype=np.float64), False, detail
