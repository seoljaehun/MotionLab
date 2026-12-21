"""Version 2 wire messages.

Version 1 is specs/003-windows-integration/contracts/protocol.md. Version 2 adds the Benchmark type list and the case
fields of the scene message (specs/005-benchmark-case-generation/contracts/catalog-protocol.md).
"""

from collections.abc import Callable
from enum import StrEnum
from math import isfinite
from sys import float_info

PROTOCOL_VERSION = 2
_MAX_FLOAT64_INT = int(float_info.max)


class ProtocolCode(StrEnum):
    MALFORMED_MESSAGE = "MALFORMED_MESSAGE"
    UNKNOWN_COMMAND = "UNKNOWN_COMMAND"
    STALE_COMMAND = "STALE_COMMAND"
    NOT_READY = "NOT_READY"
    PROTOCOL_MISMATCH = "PROTOCOL_MISMATCH"
    MODEL_MISMATCH = "MODEL_MISMATCH"
    BUSY = "BUSY"
    NOT_FOUND = "NOT_FOUND"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class ProtocolError(ValueError):
    code = ProtocolCode.MALFORMED_MESSAGE

    def __init__(self, message: str, *, close_connection: bool = False) -> None:
        super().__init__(message)
        self.close_connection = close_connection


Check = Callable[[object], bool]
Fields = dict[str, Check]


def _text(value: object) -> bool:
    return isinstance(value, str)


def _integer(value: object) -> bool:
    return type(value) is int


def _number(value: object) -> bool:
    # An integer in a real-valued field must also be representable as float64.
    return (_integer(value) and abs(value) <= _MAX_FLOAT64_INT
            or type(value) is float and isfinite(value))


def _boolean(value: object) -> bool:
    return type(value) is bool


def _object(value: object) -> bool:
    return isinstance(value, dict)


def _nullable(check: Check) -> Check:
    return lambda value: value is None or check(value)


def _one_of(*choices: str) -> Check:
    return lambda value: isinstance(value, str) and value in choices


def _array(item: Check, size: int | None = None) -> Check:
    return lambda value: (isinstance(value, (list, tuple))
                          and (size is None or len(value) == size)
                          and all(item(part) for part in value))


def _record(**fields: Check) -> Check:
    return lambda value: _object(value) and all(
        key in value and check(value[key]) for key, check in fields.items()
    )


def _sha256(value: object) -> bool:
    return (isinstance(value, str) and len(value) == 64
            and all(char in "0123456789abcdef" for char in value))


def _positive_int(value: object) -> bool:
    return _integer(value) and value > 0


_JOINTS = _array(_number, 6)
_VECTOR = _array(_number, 3)
_MODE = _one_of("KINEMATIC", "PHYSICS")
_VERDICT = _one_of("VALID", "INVALID", "INCOMPLETE")
_ACCEPTANCE = _one_of("PASS", "FAIL", "NOT_EVALUATED")
_STATUS = _one_of("READY", "RUNNING", "PAUSED", "COMPLETED", "STOPPED")
_OPTIONAL_TEXT = _nullable(_text)
_PAIR = _record(geom1=_text, geom2=_text, category=_text, distance=_number)
_CATALOG_ERROR = _nullable(_record(code=_text, message=_text))
_OBSTACLE = _record(name=_text, shape=_one_of("box", "cylinder", "sphere"),
                    position=_VECTOR, orientation=_array(_number, 4),
                    orientation_rpy=_VECTOR, size=_array(_number))
_EXECUTION = dict(run_id=_text, path_id=_text, mode=_MODE, status=_STATUS,
                  stop_reason=_OPTIONAL_TEXT,
                  pause_cause=_nullable(_one_of("USER", "CONNECTION_LOST")),
                  tick=_integer, total_ticks=_integer, path_time_s=_number, duration_s=_number)
_PHYSICS_EXECUTION = _record(ref_positions=_nullable(_JOINTS), joint_error=_nullable(_JOINTS),
                             ref_tcp_position=_nullable(_VECTOR), tcp_position_error_m=_nullable(_number))


_BENCHMARK_TYPE = _record(order=_positive_int, type_id=_text, title=_text, case_keys=_array(_text))
_BENCHMARK = _record(types=_array(_BENCHMARK_TYPE), show_review=_boolean)
_POSE = _record(position=_VECTOR, quaternion=_array(_number, 4))
_CASE = _record(type_id=_text, case_id=_text, approval_status=_one_of("pending", "approved", "approved_kinematic_only"),
                physics_limited=_boolean, goal_tcp_pose=_POSE, reference_goal_q=_JOINTS)


def _appearance(value: object) -> bool:
    return _object(value) and all(_text(name) and _array(_number, 4)(rgba) for name, rgba in value.items())


def _execution(value: object) -> bool:
    return _record(**_EXECUTION)(value) and (
        value["mode"] != "PHYSICS" or _PHYSICS_EXECUTION(value)
    )


_MESSAGES: dict[str, Fields] = {
    "hello": dict(protocol=_integer, client_id=_text, mujoco_version=_text,
                  model_sha256=_nullable(_sha256)),
    "welcome": dict(
        protocol=_integer, server_id=_text, model_id=_text, model_sha256=_sha256,
        model_size=_positive_int, mujoco_version=_text, timestep_s=_number,
        joint_names=_array(_text, 6), joint_ranges=_array(_array(_number, 2), 6),
        heartbeat_s=_number, timeout_s=_number, tcp_position_tolerance_m=_number,
        tcp_rotation_tolerance_rad=_number,
        catalog=_record(scenes=_array(_object), paths=_array(_object), benchmark=_BENCHMARK),
    ),
    "reject": dict(code=_one_of("PROTOCOL_MISMATCH", "MODEL_MISMATCH", "BUSY", "MALFORMED_MESSAGE"),
                   message=_text, expected=lambda _: True, actual=lambda _: True),
    "model": dict(sha256=_sha256),
    "ready": dict(model_id=_text, model_sha256=_sha256),
    "scene": dict(
        scene_key=_text, scene_id=_text, edited=_boolean, definition=_record(
            name=_text, base_proxy=_text, obstacles=_array(_OBSTACLE),
            initial_joint_positions=_nullable(_JOINTS),
        ),
    ),
    "snapshot": dict(
        seq=_positive_int, captured_at=_text, model_id=_text, scene_id=_text,
        sim_time_s=_number, positions=_JOINTS, velocities=_JOINTS,
        tcp=_record(position=_VECTOR, quaternion=_array(_number, 4), rpy=_VECTOR),
        check=_record(verdict=_VERDICT, violations=_array(_PAIR),
                      min_distance=_nullable(_PAIR), incomplete_reason=_OPTIONAL_TEXT),
        execution=_nullable(_execution),
    ),
    "result": dict(
        run_id=_text, path_id=_text, scene_id=_text, mode=_MODE, status=_STATUS,
        stop_reason=_OPTIONAL_TEXT, stop_message=_OPTIONAL_TEXT, error_code=_OPTIONAL_TEXT,
        record_dir=_OPTIONAL_TEXT, record_error=_CATALOG_ERROR,
        outcome=_one_of("RECORD_FAILED", "STOPPED", "VALID", "INVALID", "INCOMPLETE",
                        "PASS", "FAIL", "NOT_EVALUATED"),
    ),
    "command": dict(id=_positive_int, name=_text, args=_object),
    "response": dict(id=_positive_int, status=_one_of("applied", "rejected")),
    "error": dict(code=_text, message=_text),
    "ping": {},
    "bye": dict(reason=_one_of("APP_CLOSED", "CORE_SHUTDOWN")),
}
_COMMANDS: dict[str, Fields] = {
    "select_scene": dict(key=_text),
    "edit_obstacle": dict(scene_id=_text, name=_text, position=_VECTOR,
                          orientation_rpy=_VECTOR, size=_array(_number)),
    "set_joints": dict(scene_id=_text, positions=_JOINTS),
    "start": dict(path_id=_text, mode=_MODE),
    "pause": {},
    "resume": {},
    "stop": {},
    "reset": {},
}
_RESULTS: dict[str, Fields] = {
    "KINEMATIC": dict(
        verdict=_VERDICT, sample_count=_integer, invalid_count=_integer,
        first_invalid=_nullable(_record(index=_integer, segment=_integer, s=_number,
                                        path_time_s=_number, violations=_array(_PAIR))),
    ),
    "PHYSICS": dict(
        acceptance=_ACCEPTANCE, acceptance_reasons=_array(_text),
        final_error_max_rad=_nullable(_number), final_reach_tolerance_rad=_number,
        forbidden_contact=_nullable(_record(geom1=_text, geom2=_text, sim_time_s=_number)),
        max_joint_error_rad=_nullable(_number),
    ),
}
# Optional fields: checked only when present.
_OPTIONAL: dict[str, Fields] = {"scene": dict(case=_nullable(_CASE), appearance=_appearance)}
MESSAGE_TYPES = frozenset(_MESSAGES)
COMMAND_NAMES = frozenset(_COMMANDS)


def _validate_fields(data: dict, schema: Fields, scope: str) -> None:
    for field, check in schema.items():
        if field not in data or not check(data[field]):
            raise ProtocolError(f"{scope}.{field} is missing or invalid")


def validate_message(message: object) -> None:
    if not isinstance(message, dict):
        raise ProtocolError("message must be a JSON object")
    kind = message.get("type")
    if not isinstance(kind, str) or kind not in MESSAGE_TYPES:
        raise ProtocolError("message.type is missing or unknown")
    _validate_fields(message, _MESSAGES[kind], kind)
    optional = _OPTIONAL.get(kind, {})
    _validate_fields(message, {key: check for key, check in optional.items() if key in message}, kind)

    if kind == "command":
        # The server returns UNKNOWN_COMMAND for a well-formed command with an unknown name.
        _validate_fields(message["args"], _COMMANDS.get(message["name"], {}), "command.args")
    elif kind == "response":
        fields = (dict(seq=_positive_int) if message["status"] == "applied"
                  else dict(code=_text, field=_OPTIONAL_TEXT, message=_text))
        _validate_fields(message, fields, kind)
    elif kind == "result":
        _validate_fields(message, _RESULTS[message["mode"]], kind)
