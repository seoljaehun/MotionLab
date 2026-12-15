"""T005 WSL endpoint for the Windows rendering probe."""

import argparse
import hashlib
import socket
from datetime import datetime, timezone

import mujoco
import numpy as np

from motionlab_core.collision import CollisionChecker
from motionlab_core.kinematics import Kinematics
from motionlab_core.scene import compose_scene, load_scene
from motionlab_core.transforms import quat_to_rpy
from motionlab_protocol.framing import FrameReader, encode_frame
from motionlab_protocol.messages import PROTOCOL_VERSION


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0)
    options = parser.parse_args()
    composed = compose_scene(load_scene("configs/scenes/default.yaml"))
    model, scene, info = composed.model, composed.scene, composed.info
    buffer = np.empty(mujoco.mj_sizeModel(model), dtype=np.uint8)
    mujoco.mj_saveModel(model, None, buffer)
    blob = buffer.tobytes()
    digest = hashlib.sha256(blob).hexdigest()
    model_id, scene_id = str(info.model_id), str(scene.scene_id)
    initial = scene.initial_joint_positions
    qpos = model.qpos0.copy()
    qpos[list(info.joint_qpos_adr)] = initial
    pose = Kinematics(model, info, lambda: qpos).tcp_pose()
    check = CollisionChecker(composed).check_state(initial)

    def pair(value):
        return dict(geom1=value.geom1, geom2=value.geom2, category=value.category, distance=value.distance)

    with socket.create_server(("127.0.0.1", options.port)) as server:
        server.settimeout(45)
        print(server.getsockname()[1], flush=True)
        conn, _ = server.accept()
        with conn:
            conn.settimeout(30)
            reader = FrameReader()

            def receive(expected: str) -> dict:
                while (frame := reader.pop()) is None:
                    chunk = conn.recv(65536)
                    if not chunk:
                        raise EOFError(f"connection closed before {expected}")
                    reader.feed(chunk)
                message, _ = frame
                if message["type"] != expected:
                    raise ValueError(f"expected {expected}, got {message['type']}")
                return message

            def send(kind: str, body: bytes = b"", **fields) -> None:
                conn.sendall(encode_frame(dict(type=kind, **fields), body))

            hello = receive("hello")
            if hello["protocol"] != PROTOCOL_VERSION or hello["mujoco_version"] != mujoco.__version__:
                raise ValueError(f"protocol or MuJoCo version mismatch: {hello}")
            # These probe-only values allow the shared handshake to run ahead of R10 approval.
            send("welcome", protocol=PROTOCOL_VERSION, server_id="environment-probe", model_id=model_id,
                 model_sha256=digest, model_size=len(blob), mujoco_version=mujoco.__version__,
                 timestep_s=info.timestep, joint_names=info.joint_names, joint_ranges=info.joint_ranges.tolist(),
                 heartbeat_s=15.0, timeout_s=30.0, tcp_position_tolerance_m=0.0,
                 tcp_rotation_tolerance_rad=0.0, catalog=dict(scenes=[], paths=[]))
            send("model", blob, sha256=digest)
            ready = receive("ready")
            if (ready["model_id"], ready["model_sha256"]) != (model_id, digest):
                raise ValueError("Windows reported a different model")
            definition = scene.definition
            send("scene", scene_key="scene/default", scene_id=scene_id, edited=False, definition=dict(
                name=definition.name, base_proxy=definition.base_proxy, obstacles=[], initial_joint_positions=None))
            send("snapshot", seq=1, captured_at=datetime.now(timezone.utc).isoformat(),
                 model_id=model_id, scene_id=scene_id, sim_time_s=0.0, positions=initial.tolist(),
                 velocities=[0.0] * len(initial), execution=None,
                 tcp=dict(position=pose.position.tolist(), quaternion=pose.quaternion.tolist(),
                          rpy=quat_to_rpy(pose.quaternion)),
                 check=dict(verdict=check.verdict, violations=[pair(value) for value in check.violations],
                            min_distance=pair(check.min_distance) if check.min_distance is not None else None,
                            incomplete_reason=check.incomplete_reason))
            if receive("bye")["reason"] != "APP_CLOSED":
                raise ValueError("Windows did not report a normal close")
            print("APP_CLOSED", flush=True)


if __name__ == "__main__":
    main()
