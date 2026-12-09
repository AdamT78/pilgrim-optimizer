"""Why a position could not be projected as asked.

ONE CLASS, IN A MODULE OF ITS OWN, so the payloads can raise it without importing each other.

NOT SystemExit, WHICH IS WHAT THESE REFUSALS USED TO BE. They were written when a command line
was the only caller and ending the process WAS the error report. A served game has exactly the
same refusals and has to answer them: a projection that exits takes the request's thread with it,
which is how asking for a reach with no legal turns closed the connection without a word.

The scripts turn it back into a SystemExit, because at a command line that is still right. The
server turns it into a refusal the board can read.
"""

from __future__ import annotations


class CannotProject(Exception):
    """This position cannot be projected as asked, and the message says why."""
