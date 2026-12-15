"""T023: 앱 TOML 설정 (specs/003-windows-integration/contracts/viewer.md §실행)."""

import pytest

from motionlab_core.service.config import load_service_config
from motionlab_viewer.settings import DEFAULT_SETTINGS_PATH, SettingsError, load_settings


@pytest.fixture
def write(tmp_path):
    def write(old="", new=""):
        text = DEFAULT_SETTINGS_PATH.read_text(encoding="utf-8")
        assert old in text
        path = tmp_path / "viewer.toml"
        path.write_text(text.replace(old, new, 1), encoding="utf-8")
        return path

    return write


def test_default_settings_match_the_service_and_approved_values():
    settings = load_settings()
    assert (settings.host, settings.port) == ("127.0.0.1", load_service_config().port)
    assert settings.retry_interval_s == 1.0  # research R10
    assert (settings.shadows, settings.reflections, settings.msaa) == (False, False, 2)  # research R7
    assert len(settings.camera.lookat) == 3


@pytest.mark.parametrize(("old", "new", "field"), [
    ("port = ", "prot = ", "prot"),
    ("port = 47581", "port = 70000", "port"),
    ("port = 47581", "port = true", "port"),
    ("port = 47581", 'port = "47581"', "port"),
    ('host = "127.0.0.1"', 'host = ""', "host"),
    ("retry_interval_s = 1.0", "retry_interval_s = 0", "retry_interval_s"),
    ("connect_timeout_s = 2.0", "connect_timeout_s = inf", "connect_timeout_s"),
    ("max_fps = 60", "max_fps = -1", "max_fps"),
    ("shadows = false", "shadows = 0", "shadows"),
    ("msaa = 2", "msaa = -1", "msaa"),
    ("lookat = [0.0, 0.0, 0.55]", "lookat = [0.0, 0.0]", "camera.lookat"),
    ("distance = 2.9", "distance = 0.0", "camera.distance"),
    ("distance = 2.9", "distance = 2.9\nroll = 1.0", "camera.roll"),
    ("distance = 2.9\n", "", "camera.distance"),
])
def test_rejects_invalid_values(write, old, new, field):
    with pytest.raises(SettingsError, match=rf"^{field}: "):
        load_settings(write(old, new))


def test_rejects_unreadable_files(write, tmp_path):
    for path in (tmp_path / "missing.toml", write("port = 47581", "port = ")):
        with pytest.raises(SettingsError):
            load_settings(path)
