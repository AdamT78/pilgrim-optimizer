"""The board's own server: one game in memory, served as the payloads the board draws.

A SEPARATE FOLDER BECAUSE THIS IS A RESTART, the way ui/board_v2/ was for the drawing.
tools/play_server.py stays exactly as it is and is not maintained -- it is kept as the memory of
how the first version answered these questions, duty actions in particular, and nothing here
imports it.

WHAT IT IS NOT. It holds no rules, decomposes no turn into questions, and has no opinion about
what a decision means. The engine answers what is legal, pilgrim/io/transcript.py applies one and
writes it down, and pilgrim/io/board/ projects a position into the dictionaries the board draws.
This is the HTTP in front of those three.
"""

from tools.board_server.server import BoardServer, serve

__all__ = ["BoardServer", "serve"]
