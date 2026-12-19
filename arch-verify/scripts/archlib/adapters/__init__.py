from .go import GoAdapter
from .java import JavaAdapter
from .typescript import TypeScriptAdapter

ADAPTERS = {a.language: a() for a in (GoAdapter, JavaAdapter, TypeScriptAdapter)}


def get_adapter(language: str):
    return ADAPTERS.get(language)
