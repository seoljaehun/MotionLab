"""Prepare two independent source copies and the approved replay inputs."""
import argparse
import hashlib
import shutil
import subprocess
import tarfile
from pathlib import Path

import yaml

from common import ROOT, CONDITIONS, OPTIMIZED_FILES, PATHS, batch_dir, environment_info, tree_hashes, write_json


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def copy_worktree(destination):
    names = sorted(set(git("ls-files", "-co", "--exclude-standard", "-z").decode().split("\0")) - {""})
    for name in names:
        source = ROOT / name
        if source.is_file():
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    return {
        "commit": git("rev-parse", "HEAD").decode().strip(),
        "diff_sha256": hashlib.sha256(git("diff", "HEAD")).hexdigest(),
        "untracked": sorted(filter(None, git("ls-files", "-o", "--exclude-standard", "-z").decode().split("\0"))),
    }


def prepare_source(batch, variant, ref, core_from=None):
    src = batch / "src" / variant
    src.mkdir(parents=True)
    if ref == "WORKTREE":
        provenance = copy_worktree(src)
    else:
        commit = git("rev-parse", "--verify", ref + "^{commit}").decode().strip()
        with subprocess.Popen(["git", "archive", commit], cwd=ROOT, stdout=subprocess.PIPE) as process:
            with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
                archive.extractall(src, filter="data")
            if process.wait():
                raise RuntimeError("git archive failed")
        provenance = {"commit": commit}
    if core_from:
        source = git("rev-parse", "--verify", core_from + "^{commit}").decode().strip()
        for name in OPTIMIZED_FILES:
            (src / name).write_bytes(git("show", f"{source}:{name}"))
        provenance.update(core_from=source, core_from_files=list(OPTIMIZED_FILES))
    assets = Path("third_party/menagerie")
    (src / assets).mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / assets / "universal_robots_ur5e", src / assets / "universal_robots_ur5e")
    shutil.copy2(ROOT / assets / "LICENSE", src / assets / "LICENSE")
    provenance["hashes"] = tree_hashes(src, ("core", "configs", "third_party/menagerie"))
    config_dir = batch / "config" / variant
    config_dir.mkdir(parents=True)
    for condition, (mode, path_id) in CONDITIONS.items():
        data = yaml.safe_load((src / f"configs/replay/{mode}-example.yaml").read_text())
        path = src / PATHS[path_id]
        data.update(path=str(path), collision_policy=str(src / "configs/collision/default.yaml"),
                    tolerances=str(src / "configs/validation/tolerances.yaml"),
                    output_dir=str(batch / "raw" / variant / condition))
        # Same rule as the official reference paths, for the untimed direct path.
        if "times" not in yaml.safe_load(path.read_text()) and "timetable" not in data:
            data["timetable"] = dict(rule="constant_joint_speed", max_joint_speed_rad_s=0.5, min_segment_s=0.1)
        (config_dir / f"{condition}.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    return provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--base-core-from", metavar="COMMIT",
                        help="take the files changed by the Core optimization from this commit in the base copy")
    args = parser.parse_args()
    if args.base == "WORKTREE":
        parser.error("base must be a commit")
    batch = batch_dir(args.batch)
    batch.mkdir(parents=True)
    (batch / "logs").mkdir()
    (batch / "raw").mkdir()
    provenance = {"base": prepare_source(batch, "base", args.base, args.base_core_from),
                  "candidate": prepare_source(batch, "candidate", args.candidate)}
    if args.base_core_from:
        a, b = (provenance[variant]["hashes"] for variant in ("base", "candidate"))
        changed = sorted(name for name in a.keys() | b.keys() if a.get(name) != b.get(name))
        if changed != sorted(OPTIMIZED_FILES):
            raise RuntimeError(f"variants must differ only in the optimized files, got {changed}")
    write_json(batch / "sources.json", provenance)
    write_json(batch / "env-before.json", environment_info())
    print(batch)


if __name__ == "__main__":
    main()
