"""What other pages may ask the synth's Python for (web/composer.js): the calls of ambient/compose.py, ambient/perform.py,
ambient/material.py and ambient/alter.py."""

import json

from . import alter, asked, compose, material, perform
from .state import Invalid

CALLS = compose.CALLS | perform.CALLS | material.CALLS | alter.CALLS


class App:
    """What the worker calls (web/worker.js)."""

    def __init__(self, kept=None):
        pass

    def answer(self, call: str) -> str:
        """`call`: [its name, [what it is given], {its options}]. The answer: {"answer"}, or {"error"} in words."""
        name, given, options = json.loads(call)
        try:
            out = {"answer": CALLS[name](*given, **asked.options(CALLS[name], options))}
        except Invalid as e:
            out = {"error": str(e)}
        return json.dumps(out, ensure_ascii=False)
