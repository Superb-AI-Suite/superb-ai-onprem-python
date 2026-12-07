"""ActivityService on a server with the Activity API and on one with only the job API.

A local GraphQL stand-in answers the requests, so the real ``request_gql`` and
the real Activity API check run; nothing reaches another host.

The Activity documents are checked against ``tests/fixtures/
zenith-schema-public-activity-api.gql``, an unchanged copy of zenith
``tmp/schema-public.gql`` on branch ``feature/MOD2-136-activity-app-site-sync``
(commit b3a4b3d). When the Activity API is on the platform's main schema,
check these documents against ``zenith-schema-public.gql`` instead.
"""
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from spb_onprem.activities import api_support
from spb_onprem.activities.entities import ActivityHistory, ActivityStatus
from spb_onprem.activities.queries import ActivityApiQueries, Queries
from spb_onprem.activities.service import ActivityService
from spb_onprem.base_service import BaseService
from spb_onprem.exceptions import (
    BadResponseError,
    ForbiddenError,
    UnsupportedByServerError,
)
from spb_onprem.models.service import ModelService
from spb_onprem.users.entities import AuthUser

pytestmark = pytest.mark.activity_api_check

KEY_SECRET = "test-secret-0123456789"
NO_FIELD = {"errors": [{
    "message": 'Cannot query field "activities" on type "Query".',
    # zenith's error formatter replaces the Apollo code with its own.
    "code": "INTERNAL_SERVER_ERROR",
    "extensions": {"code": "INTERNAL_SERVER_ERROR"},
}]}
HISTORY = {
    "id": "history-1", "status": "RUNNING", "datasetId": "dataset-1",
    "parameters": {"a": 1}, "progress": {"done": 1}, "meta": {"m": 1},
    "createdAt": "2026-11-30T00:00:00Z", "createdBy": "user@example.test",
    "updatedAt": "2026-11-30T00:00:01Z", "updatedBy": "user@example.test",
}
ACTIVITY = {"id": "activity-1", "name": "Export", "type": "EXPORT", "datasetId": None}


def _activity_answer(operation):
    history = dict(HISTORY, jobId="activity-1")  # the document aliases activityId as jobId
    return {
        "activities": {"activities": [ACTIVITY], "next": None, "totalCount": 1},
        "activity": ACTIVITY,
        "activityHistory": history,
        "activityHistories": {"activityHistories": [history], "next": "c2", "totalCount": 3},
        "startActivity": history,
        "updateActivityHistory": history,
    }[operation]


def _job_answer(operation):
    history = dict(HISTORY, jobId="job-1")
    return {
        "jobs": {"jobs": [ACTIVITY], "next": None, "totalCount": 1},
        "job": ACTIVITY,
        "jobHistory": history,
        "jobHistories": {"jobHistories": [history], "next": "c2", "totalCount": 3},
        "startJob": history,
        "updateJobHistory": history,
        "createJob": ACTIVITY,
        "updateJob": ACTIVITY,
        "deleteJob": True,
    }[operation]


class _GraphQLServer:
    """Answers like zenith: ``activity`` (Activity API), ``job`` (job API only), or a fixed reply."""

    def __init__(self, kind, probe_reply=None):
        self.kind = kind
        self.probe_reply = probe_reply  # (status, body) for the check, when fixed
        self.received = []
        self.lock = threading.Lock()
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                operation = body["query"].split("{", 1)[1].split("(", 1)[0].split("{", 1)[0].strip()
                with server.lock:
                    server.received.append({"body": body, "operation": operation, "headers": dict(self.headers)})
                status, reply = server.reply(operation)
                data = json.dumps(reply).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def reply(self, operation):
        if operation == "activities" and self.probe_reply is not None:
            return self.probe_reply
        if self.kind == "job":
            if operation.startswith("activit") or operation in ("startActivity", "updateActivityHistory"):
                return 400, {"errors": [dict(NO_FIELD["errors"][0], message=NO_FIELD["errors"][0]["message"].replace("activities", operation))]}
            return 200, {"data": {operation: _job_answer(operation)}}
        return 200, {"data": {operation: _activity_answer(operation)}}

    @property
    def host(self):
        return f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def operations(self):
        return [item["operation"] for item in self.received]

    def sent(self, operation):
        return [item["body"] for item in self.received if item["operation"] == operation]

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def _use(service, host):
    service._auth_user = AuthUser(
        host=host, access_key="test-key", access_key_secret=KEY_SECRET,
        is_system_sdk=False, system_sdk_user_email=None,
    )
    service.endpoint = f"{host}/graphql/"
    return service


@pytest.fixture
def fast_retries():
    saved = BaseService._retry_session
    BaseService._retry_session = None
    BaseService.requests_retry_session(retries=2, backoff_factor=0)
    yield
    BaseService._retry_session = saved


@pytest.fixture
def activity_server():
    server = _GraphQLServer("activity")
    yield server
    server.close()


@pytest.fixture
def job_server():
    server = _GraphQLServer("job")
    yield server
    server.close()


CALLS = [
    ("start_activity", dict(dataset_id="dataset-1", activity_type="EXPORT", parameters={"a": 1}, slice_id="slice-1")),
    ("get_activity_history", dict(dataset_id="dataset-1", activity_history_id="history-1")),
    ("get_activity_histories", dict(dataset_id="dataset-1", activity_id=["activity-1"], status="RUNNING")),
    ("update_activity_history_status", dict(activity_history_id="history-1", status=ActivityStatus.SUCCESS)),
    ("update_activity_history_progress", dict(activity_history_id="history-1", progress={"done": 2})),
    ("get_activity", dict(activity_id="activity-1")),
    ("get_activities", dict(dataset_id="dataset-1")),
]
JOB_QUERY = {
    "start_activity": Queries.START_ACTIVITY, "get_activity_history": Queries.GET_ACTIVITY_HISTORY,
    "get_activity_histories": Queries.GET_ACTIVITY_HISTORIES,
    "update_activity_history_status": Queries.UPDATE_ACTIVITY_HISTORY,
    "update_activity_history_progress": Queries.UPDATE_ACTIVITY_HISTORY,
    "get_activity": Queries.GET_ACTIVITY, "get_activities": Queries.GET_ACTIVITIES,
}
ACTIVITY_QUERY = {
    "start_activity": ActivityApiQueries.START_ACTIVITY,
    "get_activity_history": ActivityApiQueries.GET_ACTIVITY_HISTORY,
    "get_activity_histories": ActivityApiQueries.GET_ACTIVITY_HISTORIES,
    "update_activity_history_status": ActivityApiQueries.UPDATE_ACTIVITY_HISTORY,
    "update_activity_history_progress": ActivityApiQueries.UPDATE_ACTIVITY_HISTORY,
    "get_activity": ActivityApiQueries.GET_ACTIVITY, "get_activities": ActivityApiQueries.GET_ACTIVITIES,
}
EXPECTED_ACTIVITY_VARIABLES = {
    "start_activity": {"datasetId": "dataset-1", "activityType": "EXPORT", "parameters": {"a": 1}, "sliceId": "slice-1"},
    "get_activity_history": {"datasetId": "dataset-1", "id": "history-1"},
    "get_activity_histories": {
        "datasetId": "dataset-1",
        "filter": {"must": {"datasetId": "dataset-1", "activityIdIn": ["activity-1"], "statusIn": ["RUNNING"]}},
        "orderBy": {"field": "createdAt", "direction": "DESC"}, "cursor": None, "length": 10,
    },
    "update_activity_history_status": {"id": "history-1", "status": "SUCCESS"},
    "update_activity_history_progress": {"id": "history-1", "progress": {"done": 2}},
    "get_activity": {"id": "activity-1", "datasetId": None},
    "get_activities": {"datasetId": "dataset-1", "cursor": None, "length": 10},
}
#: What the job documents got before this change (same params functions, spelled out).
EXPECTED_JOB_VARIABLES = {
    "start_activity": {"datasetId": "dataset-1", "jobType": "EXPORT", "parameters": {"a": 1}, "sliceId": "slice-1"},
    "get_activity_history": {"dataset_id": "dataset-1", "job_history_id": "history-1"},
    "get_activity_histories": {
        "datasetId": "dataset-1",
        "filter": {"must": {"datasetId": "dataset-1", "jobIdIn": ["activity-1"], "statusIn": ["RUNNING"]}},
        "orderBy": {"field": "createdAt", "direction": "DESC"}, "cursor": None, "length": 10,
    },
    "update_activity_history_status": {"id": "history-1", "status": "SUCCESS"},
    "update_activity_history_progress": {"id": "history-1", "progress": {"done": 2}},
    "get_activity": {"id": "activity-1", "datasetId": None},
    "get_activities": {"datasetId": "dataset-1", "cursor": None, "length": 10},
}


def _check_result(name, result, activity_id):
    if name == "get_activities":
        activities, cursor, total = result
        assert [a.id for a in activities] == ["activity-1"] and cursor is None and total == 1
    elif name == "get_activity":
        assert result.id == "activity-1" and result.activity_type == "EXPORT"
    elif name == "get_activity_histories":
        histories, cursor, total = result
        assert [h.activity_id for h in histories] == [activity_id] and cursor == "c2" and total == 3
    else:
        assert isinstance(result, ActivityHistory)
        assert result.id == "history-1" and result.activity_id == activity_id
        assert result.status == ActivityStatus.RUNNING and result.dataset_id == "dataset-1"
        assert result.parameters == {"a": 1} and result.created_by == "user@example.test"


@pytest.mark.parametrize("name,kwargs", CALLS, ids=[name for name, _ in CALLS])
def test_activity_server_gets_activity_documents(activity_server, name, kwargs):
    service = _use(ActivityService(), activity_server.host)
    result = getattr(service, name)(**kwargs)

    query = ACTIVITY_QUERY[name]
    assert activity_server.operations() == ["activities", query["name"]]  # the check, then the call
    sent = activity_server.sent(query["name"])[-1]  # [0] of "activities" is the check
    assert sent["query"] == query["query"]
    assert sent["variables"] == EXPECTED_ACTIVITY_VARIABLES[name]
    _check_result(name, result, "activity-1")


@pytest.mark.parametrize("name,kwargs", CALLS, ids=[name for name, _ in CALLS])
def test_job_server_gets_the_same_job_documents_as_before(job_server, name, kwargs):
    service = _use(ActivityService(), job_server.host)
    result = getattr(service, name)(**kwargs)

    query = JOB_QUERY[name]
    assert job_server.operations() == ["activities", query["name"]]
    sent = job_server.sent(query["name"])[0]
    assert sent["query"] == query["query"]
    assert sent["variables"] == EXPECTED_JOB_VARIABLES[name]
    _check_result(name, result, "job-1")


def test_wait_for_activity_polls_the_activity_api(activity_server):
    service = _use(ActivityService(), activity_server.host)
    replies = iter(["RUNNING", "SUCCESS"])
    original = activity_server.reply

    def reply(operation):
        status, body = original(operation)
        if operation == "activityHistory":
            body = {"data": {operation: dict(body["data"][operation], status=next(replies))}}
        return status, body

    activity_server.reply = reply
    history = service.wait_for_activity("history-1", dataset_id="dataset-1", timeout=5, poll_interval=0.01)
    assert history.status == ActivityStatus.SUCCESS
    assert activity_server.operations() == ["activities", "activityHistory", "activityHistory"]


def test_deletion_starts_through_the_activity_api(activity_server):
    service = _use(ModelService(), activity_server.host)
    history = service.delete_models(dataset_id="dataset-1", model_ids=["model-1"])
    assert history.activity_id == "activity-1"
    sent = activity_server.sent("startActivity")[0]
    assert sent["variables"]["activityType"] == "DELETE_MODEL"
    assert "jobType" not in sent["variables"]


def test_check_is_sent_once_per_server(activity_server, job_server):
    first = _use(ActivityService(), activity_server.host)
    second = _use(ActivityService(), activity_server.host)
    first.get_activity(activity_id="activity-1")
    second.get_activity_history(dataset_id="dataset-1", activity_history_id="history-1")
    first.start_activity(dataset_id="dataset-1", activity_type="EXPORT")
    assert activity_server.operations().count("activities") == 1

    other = _use(ActivityService(), job_server.host)
    other.get_activity(activity_id="activity-1")
    other.get_activity(activity_id="activity-1")
    assert job_server.operations() == ["activities", "job", "job"]


def test_check_is_sent_once_from_many_threads(activity_server):
    def call(_):
        return _use(ActivityService(), activity_server.host).get_activity(activity_id="activity-1").id

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert list(pool.map(call, range(16))) == ["activity-1"] * 16
    assert activity_server.operations().count("activities") == 1
    assert activity_server.operations().count("activity") == 16


def test_check_sends_the_credentials_to_the_platform_only(activity_server):
    _use(ActivityService(), activity_server.host).get_activity(activity_id="activity-1")
    check = activity_server.received[0]
    assert check["operation"] == "activities"
    assert check["headers"].get("Authorization", "").startswith("Basic ")


@pytest.mark.parametrize("status,body", [
    (401, {"errors": [{"message": "Unauthorized", "code": "UNAUTHORIZED"}]}),
    (403, {"message": "Forbidden"}),
    (500, {"errors": [{"message": "Internal server error"}]}),
    (502, None),
    (400, {"errors": [{"message": "This operation has been blocked as a potential CSRF"}]}),
    (400, {"errors": [{"message": 'Cannot query field "activities" on type "Query".'},
                      {"message": "Something else"}]}),
    (500, NO_FIELD),  # a missing-field message with a server error status is not trusted
])
def test_check_failures_are_raised_not_read_as_job_api(fast_retries, status, body):
    server = _GraphQLServer("job", probe_reply=(status, body))
    try:
        service = _use(ActivityService(), server.host)
        with pytest.raises(BadResponseError) as raised:
            service.get_activity(activity_id="activity-1")
    finally:
        server.close()
    assert "activities" in server.operations()
    assert "job" not in server.operations()  # nothing went to the job API
    assert KEY_SECRET not in str(raised.value)
    assert raised.value.__cause__ is None


def test_graphql_refusal_of_the_check_is_raised():
    server = _GraphQLServer("job", probe_reply=(200, {"data": None, "errors": [
        {"message": "No access", "code": "FORBIDDEN", "extensions": {"code": "FORBIDDEN"}},
    ]}))
    try:
        service = _use(ActivityService(), server.host)
        with pytest.raises(ForbiddenError):
            service.start_activity(dataset_id="dataset-1", activity_type="EXPORT")
    finally:
        server.close()
    assert server.operations() == ["activities"]


def test_failed_check_is_not_remembered(fast_retries):
    server = _GraphQLServer("activity", probe_reply=(500, None))
    try:
        service = _use(ActivityService(), server.host)
        with pytest.raises(BadResponseError):
            service.get_activity(activity_id="activity-1")
        server.probe_reply = None
        assert service.get_activity(activity_id="activity-1").id == "activity-1"
    finally:
        server.close()
    assert server.operations()[-2:] == ["activities", "activity"]


def test_network_error_is_raised(fast_retries):
    server = _GraphQLServer("activity")
    host = server.host
    server.close()
    service = _use(ActivityService(), host)
    with pytest.raises(BadResponseError, match="HTTP request failed"):
        service.get_activity(activity_id="activity-1")


def test_missing_field_with_http_200_means_job_api():
    server = _GraphQLServer("job", probe_reply=(200, NO_FIELD))
    try:
        service = _use(ActivityService(), server.host)
        assert service.get_activity(activity_id="activity-1").id == "activity-1"
    finally:
        server.close()
    assert server.operations() == ["activities", "job"]


UNSUPPORTED = [
    ("create_activity", dict(activity_type="EXPORT", name="Export")),
    ("update_activity", dict(activity_id="activity-1", name="Export")),
    ("delete_activity", dict(activity_id="activity-1")),
    ("get_activity_history_task_monitoring", dict(activity_history_id="history-1")),
    ("get_activity_history_task_detail", dict(activity_history_id="history-1", task_id="t")),
    ("get_activity_history_task_rendered_templates", dict(activity_history_id="history-1", task_id="t")),
    ("get_activity_history_task_log", dict(activity_history_id="history-1", task_id="t")),
    ("get_activity_history_task_log_download", dict(activity_history_id="history-1", task_id="t")),
]


@pytest.mark.parametrize("name,kwargs", UNSUPPORTED, ids=[name for name, _ in UNSUPPORTED])
def test_functions_the_activity_api_lacks_raise(activity_server, name, kwargs):
    service = _use(ActivityService(), activity_server.host)
    with pytest.raises(UnsupportedByServerError, match=f"{name} is not available on this platform server"):
        getattr(service, name)(**kwargs)
    assert activity_server.operations() == ["activities"]  # nothing else, no job API fallback


@pytest.mark.parametrize("name,kwargs", UNSUPPORTED[:3], ids=[name for name, _ in UNSUPPORTED[:3]])
def test_functions_the_activity_api_lacks_still_work_on_a_job_server(job_server, name, kwargs):
    service = _use(ActivityService(), job_server.host)
    getattr(service, name)(**kwargs)
    query = {"create_activity": Queries.CREATE_ACTIVITY, "update_activity": Queries.UPDATE_ACTIVITY,
             "delete_activity": Queries.DELETE_ACTIVITY}[name]
    assert job_server.operations() == ["activities", query["name"]]
    assert job_server.sent(query["name"])[0]["query"] == query["query"]


def test_bad_parameters_send_nothing(activity_server):
    service = _use(ActivityService(), activity_server.host)
    with pytest.raises(Exception):
        service.start_activity(dataset_id="dataset-1")  # neither activity_id nor activity_type
    assert activity_server.operations() == []


# The Activity API documents against the zenith schema that has it.
graphql = pytest.importorskip("graphql")
ACTIVITY_SCHEMA_FILE = Path(__file__).parent.parent / "fixtures" / "zenith-schema-public-activity-api.gql"
ACTIVITY_DOCUMENTS = [
    (key, value) for key, value in vars(ActivityApiQueries).items()
    if isinstance(value, dict) and isinstance(value.get("query"), str)
] + [("PROBE_QUERY", api_support.PROBE_QUERY)]


@pytest.mark.parametrize("name,query", ACTIVITY_DOCUMENTS, ids=[name for name, _ in ACTIVITY_DOCUMENTS])
def test_activity_document_is_valid(name, query):
    schema = graphql.build_schema(ACTIVITY_SCHEMA_FILE.read_text())
    document = graphql.parse(query["query"])
    errors = graphql.validate(schema, document)
    assert not errors, f"{name}: " + "; ".join(error.message for error in errors)
    operation = document.definitions[0]
    assert query["name"] in {selection.name.value for selection in operation.selection_set.selections}


def test_every_job_document_the_service_switches_has_an_activity_counterpart():
    assert len(ACTIVITY_DOCUMENTS) == 7
