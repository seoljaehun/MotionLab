"""T023: 독립 기준 FK (research R13).

원본 `ur5e.xml`을 XML로 직접 읽어 body `pos`·`quat`, joint `axis`, TCP site를 꺼내고 NumPy로 변환을 곱한다.
MuJoCo와 `motionlab_core`는 호출하지 않는다(헌법 III — 기대값은 검증 대상과 독립된 출처).

MJCF 규칙 중 이 모델에 필요한 것만 다룬다.

- `pos` 생략 → `0 0 0`, `quat` 생략 → `1 0 0 0`. `quat`는 `(w, x, y, z)`이며 정규화해서 쓴다(`"1 0 1 0"` 등).
- joint 속성은 명시값 → joint `class`(없으면 가장 가까운 조상 body의 `childclass`, 없으면 `main`)의 default →
  그 부모 default 순으로 찾는다. MuJoCo 기본 `axis`는 `0 0 1`.
- hinge joint는 body 원점에 있고(`pos` 생략), body 변환 뒤에 축 회전을 곱한다.
- `scene.xml`은 `ur5e.xml`을 include만 하므로 world → base 사이에 다른 변환이 없다.

T042: 동역학 기준(중력 토크)도 같은 파싱 결과로 계산한다.

- body `<inertial>`의 `mass`와 `pos`(COM, body 기준)를 읽는다. 관성 텐서는 중력 토크에 필요 없어 읽지 않는다.
- 중력 가속도는 `<option gravity>`가 있으면 그 값, 없으면 MuJoCo 기본 `0 0 -9.81`이다(`ur5e.xml`·`scene.xml` 모두 생략).
- COM Jacobian(선속도 3행)은 회전 관절 i가 COM의 조상일 때 `z_i × (p_com − p_i)`, 아니면 0이다.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import numpy as np

UR5E_XML = Path(__file__).resolve().parents[2] / "third_party" / "menagerie" / "universal_robots_ur5e" / "ur5e.xml"
TCP_SITE = "attachment_site"
_MJ_DEFAULT_AXIS = (0.0, 0.0, 1.0)
_MJ_DEFAULT_GRAVITY = (0.0, 0.0, -9.81)


@dataclass(frozen=True)
class _Body:
    name: str
    parent: str | None
    pos: np.ndarray  # (3,)
    rot: np.ndarray  # (3, 3) 부모 기준
    joint: str | None
    axis: np.ndarray | None  # (3,) 단위 벡터, body 기준
    mass: float = 0.0  # kg, <inertial mass>
    com: np.ndarray | None = None  # (3,) body 기준 COM, <inertial pos>


@dataclass(frozen=True)
class RefChain:
    bodies: tuple[_Body, ...]  # 부모가 먼저 오는 순서
    joint_names: tuple[str, ...]  # 트리 순서 = J1→J6
    tcp_body: str
    tcp_pos: np.ndarray
    tcp_rot: np.ndarray
    gravity: np.ndarray  # (3,) m/s², World


def _vec(text: str | None, default: tuple[float, ...]) -> np.ndarray:
    return np.array(default if text is None else [float(v) for v in text.split()], dtype=np.float64)


def quat_wxyz_to_matrix(q: np.ndarray) -> np.ndarray:
    w, x, y, z = np.asarray(q, dtype=np.float64) / np.linalg.norm(q)
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
        ]
    )


def axis_angle_matrix(axis: np.ndarray, angle: float) -> np.ndarray:
    """Rodrigues 공식."""
    k = np.asarray(axis, dtype=np.float64) / np.linalg.norm(axis)
    K = np.array([[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]])
    return np.eye(3) + np.sin(angle) * K + (1.0 - np.cos(angle)) * (K @ K)


def _collect_defaults(root: ET.Element) -> tuple[dict[str, ET.Element], dict[str, str | None]]:
    """default class 이름 → 요소, class → 부모 class. 최상위 이름 없는 default는 `main`."""
    elems: dict[str, ET.Element] = {}
    parents: dict[str, str | None] = {}

    def walk(el: ET.Element, parent: str | None) -> None:
        name = el.get("class", "main")
        elems[name] = el
        parents[name] = parent
        for child in el.findall("default"):
            walk(child, name)

    for top in root.findall("default"):
        walk(top, None)
    return elems, parents


def _joint_attr(joint: ET.Element, cls: str, attr: str, defaults, parents) -> str | None:
    if joint.get(attr) is not None:
        return joint.get(attr)
    c: str | None = cls
    while c is not None:
        j = defaults[c].find("joint")
        if j is not None and j.get(attr) is not None:
            return j.get(attr)
        c = parents[c]
    return None


def load_chain(xml_path: Path = UR5E_XML) -> RefChain:
    root = ET.parse(xml_path).getroot()
    defaults, parents = _collect_defaults(root)
    bodies: list[_Body] = []
    tcp: tuple[str, np.ndarray, np.ndarray] | None = None

    def walk(el: ET.Element, parent: str | None, childclass: str) -> None:
        nonlocal tcp
        name = el.get("name")
        if name is None:
            raise ValueError("every body must have a name")
        cc = el.get("childclass", childclass)
        joints = el.findall("joint")
        if len(joints) > 1:
            raise ValueError(f"body {name}: expected at most one joint")
        jname = axis = None
        if joints:
            j = joints[0]
            jtype = _joint_attr(j, j.get("class", cc), "type", defaults, parents) or "hinge"
            if jtype != "hinge" or j.get("pos") is not None:
                raise ValueError(f"joint {j.get('name')}: only hinge at body origin is supported")
            jname = j.get("name")
            axis = _vec(_joint_attr(j, j.get("class", cc), "axis", defaults, parents), _MJ_DEFAULT_AXIS)
            axis = axis / np.linalg.norm(axis)
        inertial = el.find("inertial")
        mass = 0.0 if inertial is None else float(inertial.get("mass"))
        com = _vec(None if inertial is None else inertial.get("pos"), (0.0, 0.0, 0.0))
        bodies.append(
            _Body(
                name=name,
                parent=parent,
                pos=_vec(el.get("pos"), (0.0, 0.0, 0.0)),
                rot=quat_wxyz_to_matrix(_vec(el.get("quat"), (1.0, 0.0, 0.0, 0.0))),
                joint=jname,
                axis=axis,
                mass=mass,
                com=com,
            )
        )
        for site in el.findall("site"):
            if site.get("name") == TCP_SITE:
                tcp = (
                    name,
                    _vec(site.get("pos"), (0.0, 0.0, 0.0)),
                    quat_wxyz_to_matrix(_vec(site.get("quat"), (1.0, 0.0, 0.0, 0.0))),
                )
        for child in el.findall("body"):
            walk(child, name, cc)

    worldbody = root.find("worldbody")
    if worldbody is None:
        raise ValueError("worldbody not found")
    for top in worldbody.findall("body"):
        walk(top, None, "main")
    if tcp is None:
        raise ValueError(f"site {TCP_SITE!r} not found")
    return RefChain(
        bodies=tuple(bodies),
        joint_names=tuple(b.joint for b in bodies if b.joint is not None),
        tcp_body=tcp[0],
        tcp_pos=tcp[1],
        tcp_rot=tcp[2],
        gravity=_gravity(root, xml_path),
    )


def _gravity(root: ET.Element, xml_path: Path) -> np.ndarray:
    """``<option gravity>``. 로봇 파일과 같은 폴더의 ``scene.xml``(로봇을 include)을 함께 본다."""
    scene = xml_path.with_name("scene.xml")
    for r in (ET.parse(scene).getroot() if scene.is_file() else None, root):
        if r is None:
            continue
        for opt in r.findall("option"):
            if opt.get("gravity") is not None:
                return _vec(opt.get("gravity"), _MJ_DEFAULT_GRAVITY)
    return np.array(_MJ_DEFAULT_GRAVITY)


def ref_body_poses(q, chain: RefChain | None = None) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """관절각 ``q``(J1→J6, rad)에서 body마다 World ``(position, rotation matrix)``."""
    chain = chain or load_chain()
    q = np.asarray(q, dtype=np.float64)
    if q.shape != (len(chain.joint_names),):
        raise ValueError(f"q must have shape ({len(chain.joint_names)},)")
    angle = dict(zip(chain.joint_names, q))
    out: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for b in chain.bodies:
        if b.parent is None:
            p_par, R_par = np.zeros(3), np.eye(3)
        else:
            p_par, R_par = out[b.parent]
        p = p_par + R_par @ b.pos
        R = R_par @ b.rot
        if b.joint is not None and b.axis is not None:
            R = R @ axis_angle_matrix(b.axis, angle[b.joint])
        out[b.name] = (p, R)
    return out


def ref_tcp_pose(q, chain: RefChain | None = None) -> tuple[np.ndarray, np.ndarray]:
    """TCP site(`attachment_site`)의 World ``(position, rotation matrix)``."""
    chain = chain or load_chain()
    p_b, R_b = ref_body_poses(q, chain)[chain.tcp_body]
    return p_b + R_b @ chain.tcp_pos, R_b @ chain.tcp_rot


def _ancestors(chain: RefChain) -> dict[str, tuple[str, ...]]:
    """body 이름 → 자신과 조상 body 이름(자신 포함)."""
    parent = {b.name: b.parent for b in chain.bodies}
    out: dict[str, tuple[str, ...]] = {}
    for b in chain.bodies:
        names: list[str] = []
        n: str | None = b.name
        while n is not None:
            names.append(n)
            n = parent[n]
        out[b.name] = tuple(names)
    return out


def ref_com_positions(q, chain: RefChain | None = None) -> dict[str, np.ndarray]:
    """body마다 World COM 위치 ``p_b + R_b · com``."""
    chain = chain or load_chain()
    poses = ref_body_poses(q, chain)
    return {b.name: poses[b.name][0] + poses[b.name][1] @ b.com for b in chain.bodies}


def ref_com_jacobians(q, chain: RefChain | None = None) -> dict[str, np.ndarray]:
    """body마다 COM 선속도 Jacobian(3 × 6, World, 열 = J1→J6)."""
    chain = chain or load_chain()
    poses = ref_body_poses(q, chain)
    coms = ref_com_positions(q, chain)
    ancestors = _ancestors(chain)
    joint_body = {b.joint: b for b in chain.bodies if b.joint is not None}
    out: dict[str, np.ndarray] = {}
    for b in chain.bodies:
        J = np.zeros((3, len(chain.joint_names)))
        for i, jname in enumerate(chain.joint_names):
            jb = joint_body[jname]
            if jb.name not in ancestors[b.name]:
                continue
            p_j, R_j = poses[jb.name]  # hinge는 body 원점, 축은 자기 회전에 대해 불변
            J[:, i] = np.cross(R_j @ jb.axis, coms[b.name] - p_j)
        out[b.name] = J
    return out


def ref_gravity_torque(q, chain: RefChain | None = None) -> np.ndarray:
    """중력을 버티는 관절 토크 ``−Σ J_com,iᵀ m_i g`` [N·m] (J1→J6).

    중력이 관절에 거는 일반화 힘은 ``Σ J_com,iᵀ m_i g``이고, 동역학 식 ``M q̈ + bias = τ``의 bias(속도 0일 때)는
    그 반대 부호다. 그래서 이 함수는 bias 부호(속도 0에서 정지 유지에 필요한 토크)로 돌려준다.
    """
    chain = chain or load_chain()
    jacs = ref_com_jacobians(q, chain)
    tau = np.zeros(len(chain.joint_names))
    for b in chain.bodies:
        tau -= jacs[b.name].T @ (b.mass * chain.gravity)
    return tau
