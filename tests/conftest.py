from pathlib import Path

import pytest

from tool_shortlist import spec

SPEC = spec.data_dir() / "spec3.json"


@pytest.fixture(scope="session")
def cards():
    if not SPEC.exists():
        pytest.skip("Stripe spec not downloaded: run `python -m tool_shortlist fetch`")
    return spec.load(SPEC)


@pytest.fixture(scope="session")
def by_name(cards):
    return {c.name: c for c in cards}


ROOT = Path(__file__).resolve().parent.parent
