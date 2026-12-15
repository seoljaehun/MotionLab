"""Windows 앱 실행 (specs/003-windows-integration/contracts/viewer.md §실행)."""

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO_ROOT / "core"), str(REPO_ROOT / "visualization")]

from motionlab_viewer.settings import DEFAULT_SETTINGS_PATH, SettingsError, load_settings  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(DEFAULT_SETTINGS_PATH))
    args = parser.parse_args()
    try:
        settings = load_settings(args.config)
    except SettingsError as exc:
        print(exc, file=sys.stderr)
        return 2

    from PySide6.QtWidgets import QApplication

    from motionlab_viewer.main_window import MainWindow

    app = QApplication(sys.argv[:1])
    window = MainWindow(settings)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
