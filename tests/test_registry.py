import pytest

from adapters import build_adapter
from registry import load_sources


def test_sources_yaml_is_valid():
    sources = load_sources("sources.yaml")
    assert sources, "sources.yaml must define at least one source"
    names = [s.fund for s in sources]
    assert len(names) == len(set(names)), "fund names must be unique (they are dedup keys)"


def test_build_adapter_for_every_enabled_non_email_source():
    for source in load_sources("sources.yaml"):
        if source.type == "email" or not source.enabled:
            continue
        build_adapter(source)  # must not raise


def test_unknown_key_rejected(tmp_path):
    bad = tmp_path / "sources.yaml"
    bad.write_text("sources:\n  - fund: X\n    type: rss\n    typo_field: 1\n")
    with pytest.raises(ValueError, match="typo_field"):
        load_sources(bad)
