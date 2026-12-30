"""What other pages may ask the synth's Python for (web/composer.js): the calls of ambient/compose.py, ambient/perform.py,
ambient/material.py, ambient/alter.py, ambient/mutations.py and ambient/ensemble.py."""

import json

from . import alter, asked, compose, ensemble, material, mutations, perform
from .state import Invalid

CALLS = compose.CALLS | perform.CALLS | material.CALLS | alter.CALLS | mutations.CALLS | ensemble.CALLS


class App:
    """What the worker calls (web/worker.js)."""

    def __init__(self, kept=None):
        self.players = ensemble.Players()  # the only thing that is kept from one call to the next

    def answer(self, call: str) -> str:
        """`call`: [its name, [what it is given], {its options}]. The answer: {"answer"}, or {"error"} in words."""
        name, given, options = json.loads(call)
        try:
            if name in CALLS:
                out = {"answer": CALLS[name](*given, **asked.options(CALLS[name], options))}
            else:
                out = {"answer": self.players.calls[name](*given, **(asked.options(ensemble.OPTIONS[name], options) if name in ensemble.OPTIONS else {}))}
        except Invalid as e:
            out = {"error": str(e)}
        return json.dumps(out, ensure_ascii=False)
