"""The tag rules of `d.add`."""

from ._tags import bare


def check_add(tag: str, name: str | None) -> str:
    """The key name of an instance: `name=` if given, else its tag; a tag that cannot be keyed raises."""
    bare(tag, "add")
    return name or tag
