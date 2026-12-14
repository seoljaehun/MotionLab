"""T015: 원본 Menagerie 자산이 manifest(원본 27개 파일 sha256)와 같은지 확인한다(헌법 II, research R2)."""

from motionlab_core.contracts import MENAGERIE_COMMIT
from tests._asset_integrity import MENAGERIE_DIR, diff_hashes, hash_tree, load_manifest


def test_manifest_describes_27_files_of_pinned_commit():
    manifest = load_manifest()
    assert manifest["menagerie_commit"] == MENAGERIE_COMMIT
    assert manifest["file_count"] == len(manifest["files"]) == 27


def test_original_assets_match_manifest():
    assert MENAGERIE_DIR.is_dir(), f"original assets not found: {MENAGERIE_DIR}"
    changes = diff_hashes(load_manifest()["files"], hash_tree())
    assert not changes, "original Menagerie assets differ from manifest: " + "; ".join(changes)


def test_diff_hashes_reports_each_kind():
    expected = {"a": "1", "b": "2", "c": "3"}
    actual = {"a": "1", "b": "X", "d": "4"}
    assert diff_hashes(expected, actual) == ["missing: c", "added: d", "changed: b"]
