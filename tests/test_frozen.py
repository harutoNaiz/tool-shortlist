"""Frozen files. The glossary was frozen at commit 82f6770, before any Stack Overflow title was fetched. The P8c fixes
(v2 stemmer in text.py, sdk_aliases.py) were chosen on the 43 "tuning" titles and frozen before the fresh draw.
Editing any of them would let a test set leak into the method, so these tests fail on any change."""
import hashlib

import pytest

from conftest import ROOT

FROZEN = {
    "tool_shortlist/glossary.py": "502cb4554354d57793ad82ebbb87fb4b0fe568018b225877f313d7f29c5469cb",
    "tool_shortlist/sdk_aliases.py": "323299a74105dc9ed5fc6a4686b57f87f94c7c9bf655399be40a9570d9f016da",
    "tool_shortlist/text.py": "1883ccbe4bf4ca0c1956054a73045d7a9be0a74c2b76c5fb08c70a3dfe0da6d3",
}


@pytest.mark.parametrize("path", sorted(FROZEN))
def test_frozen(path):
    data = (ROOT / path).read_bytes().replace(b"\r\n", b"\n")  # line endings normalised
    assert hashlib.sha256(data).hexdigest() == FROZEN[path]
