import warnings
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

import spb_onprem
from spb_onprem import searches
from spb_onprem.data.params import (
    DataFilterOptions,
    DataListFilter,
    MetaExistsFilter,
    MetaFilter,
    get_data_id_list_params,
    get_data_list_params,
)
from spb_onprem.data.service import DataService


def dump_filter(payload):
    data_filter = DataListFilter.model_validate(payload)
    return data_filter.model_dump(by_alias=True, exclude_unset=True)


def test_slice_id_exists_false_is_preserved_with_camel_case_alias():
    payload = {"must": {"sliceIdExists": False}}

    assert dump_filter(payload) == payload


def test_slice_id_exists_false_is_preserved_with_legacy_pascal_case_alias():
    data_filter = DataListFilter.model_validate({"must": {"SliceIdExists": False}})

    assert data_filter.model_dump(by_alias=True, exclude_unset=True) == {
        "must": {"sliceIdExists": False}
    }


def test_slice_id_exists_false_is_serialized_for_data_id_list_query():
    data_filter = DataListFilter.model_validate(
        {"must": {"sliceIdExists": False}}
    )

    assert get_data_id_list_params(
        dataset_id="dataset-1",
        data_filter=data_filter,
    )["filter"] == {"must": {"sliceIdExists": False}}


def test_slice_id_field_is_not_serialized_to_avoid_slice_filter_overlap():
    data_filter = DataListFilter.model_validate(
        {"must": {"sliceId": "slice-1", "sliceIdExists": False}}
    )

    assert get_data_id_list_params(
        dataset_id="dataset-1",
        data_filter=data_filter,
    )["filter"] == {"must": {"sliceIdExists": False}}


def test_caption_semantic_query_is_preserved():
    """Incident 2026-11-24: the filter lost captionSemanticQuery and became {"must": {}} (MOD2-99)."""
    payload = {"must": {"captionSemanticQuery": "blue"}}
    data_filter = DataListFilter.model_validate(payload)

    assert data_filter.model_dump(by_alias=True, exclude_none=True) == payload
    assert get_data_id_list_params(
        dataset_id="dataset-1",
        data_filter=data_filter,
    )["filter"] == payload


def test_fields_added_for_the_server_schema_round_trip():
    payload = {
        "must": {
            "captionExists": False,
            "createdAt": {"withinLast": {"amount": 7, "unit": "WEEK"}},
            "annotationCounts": {"type": [{"key": "box", "range": {"gte": 1}}]},
        },
        "frames": [{
            "conditions": {"counts": {"type": [{"key": "box"}]}},
            "matchingFrameCount": {"gte": 1},
        }],
        "slice": {"id": "slice-1", "must": {"labelingRound": {"gte": 2}}},
    }

    assert dump_filter(payload) == payload


@pytest.mark.parametrize("exists", [True, False])
@pytest.mark.parametrize("wrap", [
    lambda meta: {"must": {"meta": meta}},
    lambda meta: {"not": {"meta": meta}},
    lambda meta: {"slice": {"id": "slice-1", "must": {"meta": meta}}},
    lambda meta: {"slice": {"id": "slice-1", "not": {"meta": meta}}},
], ids=["must", "not", "slice.must", "slice.not"])
def test_meta_exists_is_preserved(wrap, exists):
    """The filter lost meta.exists and became {"must": {"meta": {}}}, which selects more data (MOD2-244)."""
    payload = wrap({"exists": [{"key": "camera", "exists": exists}]})
    data_filter = DataListFilter.model_validate(payload)

    assert data_filter.model_dump(by_alias=True, exclude_none=True) == payload
    for params in (get_data_list_params, get_data_id_list_params):
        assert params(dataset_id="dataset-1", data_filter=data_filter)["filter"] == payload


def test_meta_exists_goes_with_other_conditions():
    payload = {
        "must": {
            "typeIn": ["IMAGE"],
            "meta": {
                "keyword": [{"key": "weather", "equals": "rain"}],
                "exists": [{"key": "camera", "exists": True}, {"key": "speed", "exists": False}],
            },
        },
        "slice": {"id": "slice-1", "must": {"meta": {"exists": [{"key": "batch", "exists": False}]}}},
    }

    assert dump_filter(payload) == payload


def test_meta_exists_built_from_classes():
    data_filter = DataListFilter(
        must_filter=DataFilterOptions(meta=MetaFilter(exists=[MetaExistsFilter(key="camera", exists=False)]))
    )

    assert get_data_list_params(dataset_id="dataset-1", data_filter=data_filter)["filter"] == {
        "must": {"meta": {"exists": [{"key": "camera", "exists": False}]}}
    }


def test_unused_meta_exists_is_not_sent():
    """A platform without this condition rejects a request that names it, even as null."""
    payload = {
        "must": {"meta": {"keyword": [{"key": "weather", "equals": "rain"}]}},
        "slice": {"id": "slice-1", "must": {"meta": {"num": [{"key": "speed", "range": {"gte": 1}}]}}},
    }
    data_filter = DataListFilter.model_validate(payload)

    for params in (get_data_list_params, get_data_id_list_params):
        assert params(dataset_id="dataset-1", data_filter=data_filter)["filter"] == payload


@pytest.mark.parametrize("value", [{"key": "camera"}, {"exists": True}])
def test_meta_exists_needs_key_and_exists(value):
    """Both are required in the GraphQL input MetaExistsFilter."""
    with pytest.raises(ValidationError):
        MetaExistsFilter.model_validate(value)


@pytest.mark.parametrize("module", [spb_onprem, searches, spb_onprem.data.params])
def test_meta_exists_filter_is_exported_like_the_others(module):
    assert "MetaExistsFilter" in module.__all__
    assert module.MetaExistsFilter is MetaExistsFilter


def _build_and_send(method, payload):
    """Build the filter, send it with a DataService method: the sent filter and the DeprecationWarning texts."""
    service = DataService()
    service.request_gql = Mock(return_value={"data": [], "next": None, "totalCount": 0})
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        getattr(service, method)("dataset-1", data_filter=DataListFilter.model_validate(payload))
    texts = [str(w.message) for w in caught if issubclass(w.category, DeprecationWarning)]
    return service.request_gql.call_args[0][1]["filter"], texts


@pytest.mark.parametrize("method", ["get_data_list", "get_data_id_list"])
def test_meta_exists_with_deprecated_conditions_is_sent_whole_and_warns_once_each(method):
    payload = {
        "must": {"meta": {"exists": [{"key": "camera", "exists": False}]}},
        "slice": {"id": "slice-1", "must": {"labelingRound": {"gte": 1}}},
        "frames": [{"conditions": {"channelsIn": ["cam"]}}],
    }
    sent, texts = _build_and_send(method, payload)

    assert sent == payload
    assert len(texts) == 2
    assert sum("labeling_round is deprecated" in text for text in texts) == 1
    assert sum("DataFilter.frames is deprecated" in text for text in texts) == 1


@pytest.mark.parametrize("method", ["get_data_list", "get_data_id_list"])
def test_meta_conditions_alone_do_not_warn(method):
    meta = {
        "keyword": [{"key": "weather", "equals": "rain"}],
        "exists": [{"key": "camera", "exists": True}],
    }
    payload = {"must": {"meta": meta}, "slice": {"id": "slice-1", "must": {"meta": meta}}}

    assert _build_and_send(method, payload) == (payload, [])
