from __future__ import annotations


class Translator:

    def text(self, key: str, language: str) -> str:
        raise NotImplementedError
