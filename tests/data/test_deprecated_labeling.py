"""Slice data assignee, reviewer and status were removed in server v1.3.0.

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
    with pytest.warns(DeprecationWarning, match="SDK 4.0"):
        getattr(service, method)(dataset_id="ds-1", data_id="data-1", slice_id="s-1", **kwargs)
    sent_query, variables = service.request_gql.call_args[0]
    assert sent_query is query
    assert variables["dataset_id"] == "ds-1"
    assert variables["slice_id"] == "s-1"


def test_assigned_to_user_filter_warns_only_when_given():
    with pytest.warns(DeprecationWarning, match="assigned_to_user"):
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
