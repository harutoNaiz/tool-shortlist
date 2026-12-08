"""The glossary was frozen at commit 82f6770, before any Stack Overflow title was fetched or read. Changing it
would let the external test set leak into the method, so this test fails on any edit."""
import hashlib

from conftest import ROOT

FROZEN_SHA256 = "502cb4554354d57793ad82ebbb87fb4b0fe568018b225877f313d7f29c5469cb"  # line endings normalised


def test_glossary_is_frozen():
    data = (ROOT / "tool_shortlist" / "glossary.py").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == FROZEN_SHA256
