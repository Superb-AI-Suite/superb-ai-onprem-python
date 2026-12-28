"""Which API a platform server has for activities: the Activity API or the job API.

Servers of the new structure keep activity runs in their own tables and serve
them through the Activity API (``startActivity``, ``activityHistory``,
``activityHistories``, ``updateActivityHistory``, ``activity``,
``activities``, ``activityHistoryTask*``). Older servers have only the
job API (``startJob``, ``jobHistory``, ...). The two APIs take and return the
same shapes under other names, so ``ActivityService`` keeps its functions
and sends the documents of the API the server has.

The check sends the lightest Activity query once per GraphQL endpoint and
process (introspection is off on production servers, so ``__schema`` is not
used). Only a GraphQL validation error that says the server has no
``activities`` field means "job API". Any other failure (credentials,
permission, network, HTTP 5xx) is raised and nothing is remembered: guessing
"job API" there would read and write the job tables of a server that keeps
its runs in the activity tables.
"""
import re
import threading
from typing import Any, Dict, List, Optional

import requests

from spb_onprem.base_service import (
    GRAPHQL_ERROR_CLASSES,
    BaseService,
    post_without_redirects,
    redact_url_queries,
    redirect_error,
)
from spb_onprem.exceptions import (
    BadResponseError,
    GraphQLError,
    NotFoundError,
    UnsupportedByServerError,
)

#: The check: the lightest Activity query (one definition at most, only the count).
PROBE_QUERY = {
    "name": "activities",
    "query": '''
        query activities {
            activities(length: 1) {
                totalCount
            }
        }
    ''',
}

#: graphql-js validation message for a field the schema does not have. A server
#: that hides schema details still sends it, without the "Did you mean" part.
_NO_ACTIVITIES_FIELD = re.compile(r'^Cannot query field "activities" on type "Query"')

#: HTTP statuses a GraphQL server answers a validation error with
#: (Apollo Server 4 and later: 400; some older servers: 200).
_VALIDATION_ERROR_STATUSES = (200, 400)

_known: Dict[str, bool] = {}
_endpoint_locks: Dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def has_activity_api(service: BaseService) -> bool:
    """True when the server of ``service`` has the Activity API.

    Checked once per GraphQL endpoint (host, public or system API) in this
    process; threads that ask at the same time wait for the one check.

    Raises:
        BadResponseError: The check failed on the HTTP level (network, HTTP
            401/403/5xx, a redirect, a body that is not GraphQL).
        GraphQLError: The server refused the check with another GraphQL error
            (for example FORBIDDEN or UNAUTHORIZED).
    """
    endpoint = service.endpoint
    known = _known.get(endpoint)
    if known is not None:
        return known
    with _locks_guard:
        lock = _endpoint_locks.setdefault(endpoint, threading.Lock())
    with lock:
        known = _known.get(endpoint)
        if known is None:
            known = _probe(service)
            _known[endpoint] = known
        return known


def forget_activity_api_checks() -> None:
    """Forget every remembered check, e.g. after a server was upgraded."""
    with _locks_guard:
        _known.clear()


def require_job_api(service: BaseService, function_name: str) -> None:
    """Raise when the server has the Activity API, which lacks ``function_name``.

    Such a call is not sent to the job API: that API keeps its records in
    other tables than the ones the server now runs activities from.

    Raises:
        UnsupportedByServerError: The server has the Activity API.
    """
    if has_activity_api(service):
        raise UnsupportedByServerError(
            f"{function_name} is not available on this platform server. It runs activities "
            "through the Activity API, which does not offer this yet; the SDK does not fall "
            "back to the older job API, whose records are kept apart."
        )


def _graphql_error(errors: List[Any]) -> Exception:
    """The SDK error ``request_gql`` raises for these GraphQL errors."""
    errors = [error if isinstance(error, dict) else {"message": str(error)} for error in errors]
    for error in errors:
        if BaseService._graphql_error_code(error) == "NOT_FOUND":
            not_found = NotFoundError(error.get("message", "Not found"))
            not_found.code = "NOT_FOUND"
            not_found.details = BaseService._graphql_error_details(error)
            return not_found
    first = errors[0]
    code = BaseService._graphql_error_code(first)
    error_class = GRAPHQL_ERROR_CLASSES.get(code, GraphQLError)
    return error_class(
        f"GraphQL errors: {', '.join(BaseService._graphql_error_message(error) for error in errors)}",
        code=code,
        details=BaseService._graphql_error_details(first),
        errors=errors,
    )


def _says_no_activities_field(errors: Any) -> bool:
    if not isinstance(errors, list) or not errors:
        return False
    return all(
        isinstance(error, dict)
        and isinstance(error.get("message"), str)
        and _NO_ACTIVITIES_FIELD.match(error["message"])
        for error in errors
    )


def _probe(service: BaseService) -> bool:
    """Send the check. True: Activity API. False: job API. Otherwise raise."""
    endpoint = service.endpoint
    session = service.requests_retry_session()
    try:
        # No redirects and no credentials elsewhere, as in request_gql.
        response = post_without_redirects(
            session.post,
            endpoint,
            json={"query": PROBE_QUERY["query"], "variables": {}},
            headers=service._auth_user.auth_headers,
        )
        if 300 <= response.status_code < 400:
            raise redirect_error(endpoint, response)
        body: Optional[Any]
        try:
            body = response.json()
        except ValueError:
            body = None
        errors = body.get("errors") if isinstance(body, dict) else None
        if response.status_code in _VALIDATION_ERROR_STATUSES and _says_no_activities_field(errors):
            return False
        response.raise_for_status()
        if not isinstance(body, dict):
            raise BadResponseError("The Activity API check got a response that is not a GraphQL result.")
        if errors:
            raise _graphql_error(errors)
        data = body.get("data")
        if not isinstance(data, dict) or not isinstance(data.get(PROBE_QUERY["name"]), dict):
            raise BadResponseError(f"Missing '{PROBE_QUERY['name']}' in response data")
        return True
    except requests.exceptions.RequestException as e:
        # As in request_gql: no exception chain, URL queries hidden, no headers.
        raise BadResponseError(f"HTTP request failed: {redact_url_queries(str(e), endpoint)}") from None
    finally:
        session.close()


def request_activity_or_job(
    service: BaseService,
    job_query: Dict[str, Any],
    activity_query: Dict[str, Any],
    job_variables: Dict[str, Any],
):
    """Send the Activity document when the server has the Activity API, else the job document.

    ``job_variables`` are the variables the job document takes (built and
    checked before anything is sent); the Activity document gets them through
    its ``from_job_variables``.

    Returns:
        Tuple[dict, Any]: The document sent and what ``request_gql`` returned.
    """
    if has_activity_api(service):
        return activity_query, service.request_gql(
            activity_query, activity_query["from_job_variables"](job_variables)
        )
    return job_query, service.request_gql(job_query, job_variables)
