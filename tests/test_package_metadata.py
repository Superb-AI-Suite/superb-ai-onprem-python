from importlib.metadata import requires

from packaging.requirements import Requirement


def test_installed_metadata_requires_pydantic_v2():
    dependency = next(
        requirement
        for item in requires("superb-ai-onprem") or []
        if (requirement := Requirement(item)).name == "pydantic"
    )

    assert "1.10.26" not in dependency.specifier
    assert "2.0.3" not in dependency.specifier
    assert "2.11.7" in dependency.specifier
    assert "2.13.4" in dependency.specifier
    assert "3.0.0" not in dependency.specifier
