"""Core 서비스 CLI (specs/003-windows-integration/contracts/service.md §CLI)."""

from __future__ import annotations

import argparse
import logging
import signal
import sys

from ..errors import CoreError
from .base_model import build_base_model
from .catalog import RequestError, load_catalog
from .config import DEFAULT_SERVICE_CONFIG_PATH, load_service_config
from .server import HOST, CoreServer
from .session import Session


class _StopRequested(Exception):
    """A stop signal arrived before the server was ready."""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m motionlab_core.service", description=__doc__)
    parser.add_argument("--config", default=str(DEFAULT_SERVICE_CONFIG_PATH))
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    server: CoreServer | None = None

    def on_signal(*_: object) -> None:
        if server is None:
            raise _StopRequested
        server.stop()

    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, on_signal)
    try:
        config = load_service_config(args.config)
        base_model = build_base_model()
        with Session(config, load_catalog(config)) as session:
            try:
                server = CoreServer(config, session, base_model)
            except OSError as exc:
                print(f"cannot listen on {HOST}:{config.port}: {exc}", file=sys.stderr)
                return 2
            print(f"listening on {HOST}:{server.port}", flush=True)
            server.serve()
    except _StopRequested:
        return 0
    except (CoreError, RequestError) as exc:
        print(exc, file=sys.stderr)
        return 1 if server is not None else 2
    except Exception:
        logging.getLogger(__name__).exception("the service failed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
