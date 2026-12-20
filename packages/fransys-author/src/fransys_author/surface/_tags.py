"""The bare-tag rule: a call gives the aspect's prefix, the author never writes it."""

from fransys_author.errors import AuthorError
from fransys_model.vocab import DESIGNATION_SCHEME, SCHEME, Aspect

_ASPECT = {
    "device": Aspect.PRODUCT,
    "terminal_strip": Aspect.PRODUCT,
    "cable": Aspect.PRODUCT,
    "harness": Aspect.PRODUCT,
    "rack": Aspect.PRODUCT,
    "add": Aspect.PRODUCT,
    "location": Aspect.LOCATION,
    "function": Aspect.FUNCTION,
}


def bare(tag: str, call: str) -> str:
    """`tag` unchanged; one that starts with `-`, `+` or `=` raises, naming `call`'s own prefix."""
    if not tag or tag[0] in SCHEME.sign_characters():
        sign = DESIGNATION_SCHEME.sign(_ASPECT[call])
        msg = f"write {tag[1:] or '<tag>'}; {call}() adds the {sign}"
        raise AuthorError(msg)
    return tag


_EXAMPLE = {"terminal_strip": "X1", "cable": "W1"}


def required_tag(tag: str | None, call: str) -> str:
    """`tag` after `bare`; `None` raises, naming the call that takes a tag."""
    if tag is None:
        msg = f'{call}() takes a tag, not None: write d.{call}("{_EXAMPLE[call]}", ...); name= only sets the key'
        raise AuthorError(msg)
    return bare(tag, call)
