"""Server v1.2.0 and later does not support slice data assignee, reviewer and status.

SDK 3.x keeps the calls and filters and only warns (COMPAT mod2-173-labeling-removed).
"""
import warnings
from unittest.mock import Mock

import pytest

from spb_onprem.data.enums import DataStatus
from spb_onprem.data.params import DataFilterOptions, DataListFilter
from spb_onprem.data.params.data_list import (
    DataSlicePropertiesFilter,
    DataSliceStatusFilterOption,
    DataSliceUserFilterOption,
)
from spb_onprem.data.queries import Queries
from spb_onprem.data.service import DataService

_DATA = {"id": "data-1", "datasetId": "ds-1"}


def _service():
    service = DataService()
    service.request_gql = Mock(return_value=_DATA)
    return service


@pytest.mark.parametrize(
    "method, query, kwargs",
    [
        ("change_data_status", Queries.CHANGE_DATA_STATUS, {"status": DataStatus.COMPLETED}),
        ("change_data_labeler", Queries.CHANGE_DATA_LABELER, {"labeler": "user-1"}),
        ("change_data_reviewer", Queries.CHANGE_DATA_REVIEWER, {"reviewer": "user-1"}),
    ],
)
def test_change_calls_warn_and_still_call_the_server(method, query, kwargs):
    service = _service()
    with pytest.warns(DeprecationWarning, match="server v1.2.0 and later does not support .* removed in SDK 4.0"):
        getattr(service, method)(dataset_id="ds-1", data_id="data-1", slice_id="s-1", **kwargs)
    sent_query, variables = service.request_gql.call_args[0]
    assert sent_query is query
    assert variables["dataset_id"] == "ds-1"
    assert variables["slice_id"] == "s-1"


def test_assigned_to_user_filter_warns_only_when_given():
    with pytest.warns(
        DeprecationWarning, match="assigned_to_user is deprecated. Server v1.2.0 and later does not support"
    ):
        f = DataFilterOptions(assigned_to_user="user-1")
    assert f.assigned_to_user == "user-1"

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        DataFilterOptions(key_contains="a")


def test_slice_filters_warn_only_when_given():
    with pytest.warns(DeprecationWarning, match="labeler"):
        f = DataSlicePropertiesFilter(labeler=DataSliceUserFilterOption(equals="u"))
    assert f.labeler.equals == "u"
    with pytest.warns(DeprecationWarning, match="reviewer"):
        DataSlicePropertiesFilter(reviewer=DataSliceUserFilterOption(exists=True))
    with pytest.warns(DeprecationWarning, match="status"):
        DataSlicePropertiesFilter(status=DataSliceStatusFilterOption(equals="LABELED"))
    with pytest.warns(DeprecationWarning, match="assigned_to_user"):
        DataSlicePropertiesFilter(assigned_to_user="u")

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        DataSlicePropertiesFilter(labeling_round=None)
        DataListFilter(must_filter=DataFilterOptions(key_contains="a"))


# --- the warning must be attributed to the caller, so default filters show it ---

import os
import subprocess
import sys
import textwrap
import types

import spb_onprem


def _in_user_module(code_body):
    """Run `code_body` inside a function of a fresh non-SDK module and return the recorded warnings."""
    source = "def run(ns):\n" + textwrap.indent(textwrap.dedent(code_body), "    ")
    module = types.ModuleType("user_code_for_test")
    module.__file__ = "user_code_for_test.py"
    exec(compile(source, "user_code_for_test.py", "exec"), module.__dict__)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("default")
        module.run({"DataFilterOptions": DataFilterOptions,
                    "DataSlicePropertiesFilter": DataSlicePropertiesFilter,
                    "DataSliceUserFilterOption": DataSliceUserFilterOption,
                    "service": _service()})
    return [w for w in caught if issubclass(w.category, DeprecationWarning)]


def test_filter_warning_points_at_the_caller_not_the_sdk():
    caught = _in_user_module("ns['DataFilterOptions'](assigned_to_user='u')\n")
    assert len(caught) == 1
    assert caught[0].filename == "user_code_for_test.py"
    assert "spb_onprem" not in caught[0].filename


def test_service_warning_points_at_the_caller():
    caught = _in_user_module(
        "ns['service'].change_data_labeler(dataset_id='d', data_id='x', slice_id='s', labeler='u')\n"
    )
    assert len(caught) == 1
    assert caught[0].filename == "user_code_for_test.py"


def test_several_deprecated_fields_warn_once_naming_all():
    caught = _in_user_module(
        "ns['DataSlicePropertiesFilter'](labeler=ns['DataSliceUserFilterOption'](equals='u'),"
        " reviewer=ns['DataSliceUserFilterOption'](exists=True), assigned_to_user='u')\n"
    )
    assert len(caught) == 1
    text = str(caught[0].message)
    for name in ("labeler", "reviewer", "assigned_to_user"):
        assert name in text


def test_visible_with_python_default_filters_from_main():
    """Python's default filters show a DeprecationWarning only when it is attributed to __main__.

    Before the helper the warning was attributed to the SDK file, so it was hidden even when
    the user's own script (``__main__``) created the filter inside a function.
    """
    code = textwrap.dedent(
        """
        from spb_onprem.data.params import DataFilterOptions

        def make():
            return DataFilterOptions(assigned_to_user='u')

        make()
        """
    )
    repo_root = os.path.dirname(os.path.dirname(spb_onprem.__file__))
    result = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60, cwd=repo_root,
    )
    assert result.returncode == 0, result.stderr
    assert "DeprecationWarning" in result.stderr
    assert "assigned_to_user" in result.stderr
    assert "spb_onprem" not in result.stderr.split("DeprecationWarning")[0]


def test_labeling_round_and_status_changed_at_filters_warn_only_when_given():
    # MOD2-172: server v1.2.0 and later returns BAD_REQUEST; SDK 3.x only warns and still serializes them.
    from spb_onprem.data.params.data_list import NumericRangeFilter, DateTimeRangeFilterOption

    with pytest.warns(DeprecationWarning, match="labeling_round"):
        f = DataSlicePropertiesFilter(labeling_round=NumericRangeFilter(gte=1))
    assert f.model_dump(by_alias=True, exclude_none=True)["labelingRound"]["gte"] == 1
    with pytest.warns(DeprecationWarning, match="status_changed_at"):
        f = DataSlicePropertiesFilter(status_changed_at=DateTimeRangeFilterOption())
    assert "statusChangedAt" in f.model_dump(by_alias=True, exclude_none=True)
    with pytest.warns(DeprecationWarning, match="labeling_round, status_changed_at") as caught:
        DataSlicePropertiesFilter(
            labeling_round=NumericRangeFilter(gte=1), status_changed_at=DateTimeRangeFilterOption()
        )
    assert len(caught) == 1

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        DataSlicePropertiesFilter(tags=None, labeling_round=None, status_changed_at=None)


# --- once per filter object, however the filter is built ---

def _nested_objects():
    from spb_onprem.data.params.data_list import DataSliceFilter, NumericRangeFilter

    return DataListFilter(
        must_filter=DataFilterOptions(assigned_to_user="u"),
        slice=DataSliceFilter(
            id="s", must_filter=DataSlicePropertiesFilter(labeling_round=NumericRangeFilter(gte=1))
        ),
    )


def _objects_added_step_by_step():
    from spb_onprem.data.params.data_list import DataSliceFilter, NumericRangeFilter

    options = DataFilterOptions(assigned_to_user="u")
    properties = DataSlicePropertiesFilter(labeling_round=NumericRangeFilter(gte=1))
    slice_filter = DataSliceFilter(id="s", must_filter=properties)
    first = DataListFilter(must_filter=options, slice=slice_filter)
    return DataListFilter(must_filter=first.must_filter, slice=first.slice)


def _from_dict():
    return DataListFilter.model_validate(
        {"must": {"assignedToUser": "u"}, "slice": {"id": "s", "must": {"labelingRound": {"gte": 1}}}}
    )


@pytest.mark.parametrize("build", [_nested_objects, _objects_added_step_by_step, _from_dict])
def test_each_filter_object_warns_once_and_is_still_sent(build):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        data_filter = build()
    owners = sorted(str(w.message).split(":")[0] for w in caught if issubclass(w.category, DeprecationWarning))

    assert owners == ["DataFilterOptions", "DataSlicePropertiesFilter"]
    assert data_filter.model_dump(by_alias=True, exclude_unset=True) == {
        "must": {"assignedToUser": "u"},
        "slice": {"id": "s", "must": {"labelingRound": {"gte": 1}}},
    }
