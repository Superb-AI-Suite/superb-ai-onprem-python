"""Shared test setup.

Services read the platform host from ``~/.spb/onprem-config``, so a test that
lets the Activity API check run would send it to a real server. By default
every test talks to a server without the Activity API (the job API), which is
what the tests that answer ``request_gql`` with job-shaped data describe; no
check request is sent. Tests of the check itself, or of an Activity API
server, are marked ``activity_api_check`` and set up their own server.
"""
import pytest

from spb_onprem.activities import api_support


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "activity_api_check: run the real Activity API check (the test supplies the server).",
    )


@pytest.fixture(autouse=True)
def _job_api_server_by_default(request, monkeypatch):
    api_support.forget_activity_api_checks()
    if request.node.get_closest_marker("activity_api_check") is None:
        def _no_check(service):
            return False

        monkeypatch.setattr(api_support, "has_activity_api", _no_check)
    yield
    api_support.forget_activity_api_checks()
