"""annotation_stats input and annotation group/sub class count filters are deprecated.

Server v1.2.0 and later ignores ``annotation_stats`` and returns an error for a filter with
``annotationCounts.group`` or ``subClass`` values. SDK 3.x sends the same requests and only warns.
"""
import warnings

import pytest

from spb_onprem import AnnotationCountsFilter, CountFilter, DataFilterOptions, DataListFilter
from spb_onprem.data.entities import Data, DataAnnotationStat
from spb_onprem.data.params.data_list import DataSliceFilter, DataSlicePropertiesFilter
from spb_onprem.data.queries import Queries
from spb_onprem.data.service import DataService

STAT_ROW = {"type": "box", "group": "g", "annotationClass": "car", "subClass": "s", "count": 2}
RESPONSE = {
    "id": "data-1",
    "datasetId": "ds-1",
    "annotationStats": [STAT_ROW],
    "slices": [{"id": "s-1", "annotationStats": [STAT_ROW]}],
}
COUNT = [{"key": "a", "range": {"gte": 1}}]

UPDATE_CALLS = [
    ("update_data", Queries.UPDATE, {"dataset_id": "ds-1", "data_id": "data-1"}),
    ("update_data_slice", Queries.UPDATE_DATA_SLICE, {"dataset_id": "ds-1", "data_id": "data-1", "slice_id": "s-1"}),
]


def _record(call):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = call()
    return result, [w for w in caught if issubclass(w.category, DeprecationWarning)]


def _service(response=RESPONSE):
    """A service that keeps its requests in ``sent`` instead of calling the platform."""
    service = DataService()
    service.sent = []

    def request_gql(query, variables):
        service.sent.append((query, variables))
        return response

    service.request_gql = request_gql
    return service


@pytest.mark.parametrize("method, query, ids", UPDATE_CALLS)
@pytest.mark.parametrize("value, sent", [
    (None, None),
    ([], []),
    ([DataAnnotationStat(type="box", annotation_class="car", count=2)] * 2,
     [{"type": "box", "annotationClass": "car", "count": 2}] * 2),
], ids=["None", "empty", "rows"])
def test_annotation_stats_warns_once_and_is_still_sent(method, query, ids, value, sent):
    service = _service()
    _, caught = _record(lambda: getattr(service, method)(**ids, annotation_stats=value))

    assert len(caught) == 1
    text = str(caught[0].message)
    assert text.startswith(f"{method}(): annotation_stats is deprecated.")
    assert "Server v1.2.0 and later ignores this value" in text
    assert "computed by the server from the latest annotation" in text
    assert caught[0].filename == __file__  # points at the caller
    assert service.sent == [(query, {**ids, "annotation_stats": sent})]


@pytest.mark.parametrize("method, query, ids", UPDATE_CALLS)
def test_update_without_annotation_stats_does_not_warn(method, query, ids):
    """The response holds annotation stats with a group and a sub class; reading them does not warn either."""
    service = _service()
    data, caught = _record(lambda: getattr(service, method)(**ids, meta=None))

    assert caught == []
    assert service.sent == [(query, {**ids, "meta": None})]
    assert data.annotation_stats[0].group == "g"
    assert data.slices[0].annotation_stats[0].sub_class == "s"


def test_reading_annotation_stats_does_not_warn():
    service = _service({"data": [RESPONSE], "next": None, "totalCount": 1})
    assert _record(lambda: service.get_data_list("ds-1"))[1] == []
    assert _record(lambda: Data.model_validate(RESPONSE))[1] == []


@pytest.mark.parametrize("counts, names", [
    ({"group": COUNT}, "group is deprecated"),
    ({"subClass": COUNT}, "sub_class is deprecated"),
    ({"group": COUNT, "subClass": COUNT, "class": COUNT}, "group, sub_class are deprecated"),
])
@pytest.mark.parametrize("wrap", [
    lambda counts: {"must": {"annotationCounts": counts}},
    lambda counts: {"slice": {"id": "s-1", "not": {"annotationCounts": counts}}},
], ids=["must", "slice.not"])
def test_group_and_sub_class_counts_warn_once_and_are_still_sent(wrap, counts, names):
    payload = wrap(counts)
    service = _service({"data": [], "next": None, "totalCount": 0})
    _, caught = _record(
        lambda: service.get_data_list("ds-1", data_filter=DataListFilter.model_validate(payload))
    )

    assert len(caught) == 1
    text = str(caught[0].message)
    assert text.startswith(f"AnnotationCountsFilter: {names}.")
    assert "Server v1.2.0 and later does not support annotation group and sub class counts" in text
    assert "returns an error for a query with these filters" in text
    assert caught[0].filename == __file__
    assert service.sent[0][1]["filter"] == payload


def test_counts_filter_object_warns_once_when_put_in_other_filters():
    def build():
        counts = AnnotationCountsFilter(group=[CountFilter(key="a")])
        return DataListFilter(
            must_filter=DataFilterOptions(annotation_counts=counts),
            slice=DataSliceFilter(id="s-1", must_filter=DataSlicePropertiesFilter(annotation_counts=counts)),
        )

    assert len(_record(build)[1]) == 1


@pytest.mark.parametrize("counts", [
    {},
    {"group": None, "subClass": None},
    {"group": [], "subClass": []},
    {"type": COUNT, "class": COUNT},
])
def test_counts_without_group_or_sub_class_values_do_not_warn(counts):
    payload = {"must": {"annotationCounts": counts}}
    data_filter, caught = _record(lambda: DataListFilter.model_validate(payload))

    assert caught == []
    assert data_filter.model_dump(by_alias=True, exclude_unset=True) == payload
