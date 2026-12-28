"""Frame index search is deprecated in the SDK (MOD2-161, C52-8).

Nothing is removed. A filter with ``frames`` values, or
``include_selected_frames=True``, emits one DeprecationWarning per call. The
request sent to the server and the returned shape are unchanged.
"""
import warnings
from unittest.mock import Mock

import pytest

from spb_onprem.data.params import (
    DataFilter,
    DataListFilter,
    FrameFilter,
    FrameFilterOptions,
    get_data_id_list_params,
    get_data_list_params,
)
from spb_onprem.data.queries import Queries
from spb_onprem.data.service import DataService

FRAMES_FILTER = {"frames": [{"conditions": {"channelsIn": ["cam"]}}]}


def _service(response=None):
    service = DataService()
    service.request_gql = Mock(
        return_value=response
        or {"data": [], "next": None, "totalCount": 0, "selectedFrames": []}
    )
    return service


def _deprecations(records):
    return [w for w in records if issubclass(w.category, DeprecationWarning)]


def _call(service, method, **kwargs):
    with warnings.catch_warnings(record=True) as records:
        warnings.simplefilter("always")
        result = getattr(service, method)("dataset-1", **kwargs)
    return result, _deprecations(records)


@pytest.mark.parametrize("method", ["get_data_list", "get_data_id_list"])
def test_frames_value_warns_once(method):
    flt = DataListFilter.model_validate(FRAMES_FILTER)
    _, warned = _call(_service(), method, data_filter=flt)
    assert len(warned) == 1
    text = str(warned[0].message)
    assert "Server v1.2.0 and later does not support frame index search" in text
    assert "returns an error for a non-empty value." in text
    assert warned[0].filename == __file__  # points at the caller


@pytest.mark.parametrize("method", ["get_data_list", "get_data_id_list"])
def test_frames_and_include_selected_frames_warn_once_together(method):
    flt = DataListFilter.model_validate(FRAMES_FILTER)
    _, warned = _call(_service(), method, data_filter=flt, include_selected_frames=True)
    assert len(warned) == 1
    assert "Server v1.2.0 and later does not support frame index search and always returns an empty list." in str(warned[0].message)
    assert "returns an error for a non-empty value." in str(warned[0].message)


@pytest.mark.parametrize("method", ["get_data_list", "get_data_id_list"])
def test_include_selected_frames_warns(method):
    _, warned = _call(_service(), method, include_selected_frames=True)
    assert len(warned) == 1
    assert "Server v1.2.0 and later does not support frame index search and always returns an empty list." in str(warned[0].message)


@pytest.mark.parametrize("method", ["get_data_list", "get_data_id_list"])
@pytest.mark.parametrize("frames", [None, []])
def test_empty_or_none_frames_do_not_warn(method, frames):
    flt = DataListFilter(frames=frames)
    _, warned = _call(_service(), method, data_filter=flt)
    assert warned == []
    _, warned = _call(_service(), method, data_filter=DataListFilter.model_validate({"must": {"keyContains": "a"}}))
    assert warned == []
    _, warned = _call(_service(), method)
    assert warned == []


def test_frames_at_any_depth_warns():
    from spb_onprem.data.params import frame_deprecation_message

    nested = DataFilter(frames=[FrameFilter(conditions=FrameFilterOptions(channels_in=["cam"]))])
    assert frame_deprecation_message(nested)
    assert frame_deprecation_message({"must": {}, "x": [{"frames": [{}]}]})
    assert frame_deprecation_message({"x": {"frames": []}, "y": {"frames": None}}) is None


def test_delete_paths_warn_once_for_frames_filter():
    service = DataService()
    service.request_gql = Mock(
        return_value={"id": "h", "jobId": "j", "datasetId": "dataset-1", "status": "PENDING"}
    )
    with warnings.catch_warnings(record=True) as records:
        warnings.simplefilter("always")
        service.delete_data("dataset-1", data_filter=FRAMES_FILTER)
    assert len(_deprecations(records)) == 1


def test_request_is_unchanged():
    flt = DataListFilter.model_validate(FRAMES_FILTER)
    service = _service()
    _call(service, "get_data_list", data_filter=flt, include_selected_frames=True)
    query, variables = service.request_gql.call_args[0]
    assert query is Queries.GET_LIST
    assert variables["filter"] == flt.model_dump(by_alias=True, exclude_unset=True)
    assert variables["filter"] == {"frames": [{"conditions": {"channelsIn": ["cam"]}}]}
    assert variables == get_data_list_params(dataset_id="dataset-1", data_filter=flt)
    assert get_data_id_list_params(dataset_id="d", data_filter=flt)["filter"] == variables["filter"]


@pytest.mark.parametrize("key", ["GET_LIST", "GET_ID_LIST"])
def test_query_still_selects_selected_frames(key):
    query = getattr(Queries, key)["query"]
    assert "selectedFrames {" in query
    assert "selectedFrameIndex" in query


def test_return_shape_is_unchanged():
    response = {"data": [], "next": "n", "totalCount": 3, "selectedFrames": [{"x": 1}]}
    for method in ("get_data_list", "get_data_id_list"):
        result, _ = _call(_service(response), method)
        assert result == ([], "n", 3)
        result, _ = _call(_service(response), method, include_selected_frames=True)
        assert result == ([], "n", 3, [{"x": 1}])


def test_deprecated_names_still_exported_and_documented():
    import spb_onprem
    from spb_onprem import searches

    for name in ("FrameFilter", "FrameFilterOptions", "FrameCountsFilter"):
        cls = getattr(spb_onprem, name)
        assert getattr(searches, name) is cls
        assert "Deprecated: server v1.2.0 and later does not support frame index search" in cls.__doc__
    description = DataFilter.model_fields["frames"].description
    assert description.startswith("Deprecated: Server v1.2.0 and later does not support frame index search")
    assert DataListFilter.model_fields["frames"].description.startswith("Deprecated:")
