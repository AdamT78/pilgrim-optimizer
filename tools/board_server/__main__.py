"""Run the board's server: python3 -m tools.board_server [--port N]."""

from __future__ import annotations

import argparse

from tools.board_server.server import serve


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8779)
    args = ap.parse_args()
    server = serve(args.port)
    host, port = server.server_address[:2]
    print("the board's server is on http://%s:%d -- POST /start to begin" % (host, port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
