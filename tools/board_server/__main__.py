"""Run the board's server: python3 -m tools.board_server [--port N]."""

from __future__ import annotations

import argparse
import time

from tools.board_server.server import serve


def _bound(port: int, *, patience: float = 5.0):
    """The server, bound, waiting out a port the last process has not finished with.

    A RELAUNCH HANDS THE PORT OVER AND THE HANDOVER IS NOT INSTANT. `POST /relaunch` closes
    the listening socket and execs a fresh process onto the same address; the kernel can still
    be holding it for a moment when the new one asks. Measured: one run in three of the
    guard that drives a real relaunch, which is a board that sometimes does not come back --
    and a board that does not come back cannot be restarted by the button that restarts it.

    SECONDS AND NOT FOREVER. Somebody else's server on this port is a different problem with a
    different answer, and waiting quietly on one would look exactly like this one hanging. It
    gives up and says which port it could not have.
    """
    waited, step = 0.0, 0.1
    while True:
        try:
            return serve(port)
        except OSError:
            if waited >= patience:
                raise
            time.sleep(step)
            waited += step


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8779)
    args = ap.parse_args()
    server = _bound(args.port)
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
