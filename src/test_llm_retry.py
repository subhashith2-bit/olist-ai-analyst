
from unittest.mock import Mock, patch

import pytest
from src import llm


class FakeAPIError(Exception):
    def __init__(self, code):
        super().__init__(f"Simulated API error {code}")
        self.code = code


class FakeResponse:
    text = "Simulated successful response"


@pytest.fixture
def fake_client():
    client = Mock()
    return client


def test_retry_success(fake_client):
    fake_client.models.generate_content.side_effect = [
        FakeAPIError(503),
        FakeAPIError(503),
        FakeResponse()
    ]

    with patch.object(llm, "get_client", return_value=fake_client):
        with patch.object(llm, "APIError", FakeAPIError):
            with patch.object(llm.time, "sleep"):
                with patch.object(
                    llm.random, "uniform", return_value=0.1
                ):
                    result = llm.call_llm("Test prompt")

    assert result == "Simulated successful response"
    assert fake_client.models.generate_content.call_count == 3
    assert llm.LAST_USED_MODEL == llm.MODEL_NAME


def test_no_retry_for_permanent_error(fake_client):
    fake_client.models.generate_content.side_effect = FakeAPIError(401)

    with patch.object(llm, "get_client", return_value=fake_client):
        with patch.object(llm, "APIError", FakeAPIError):
            with pytest.raises(FakeAPIError):
                llm.call_llm("Test prompt")

    assert fake_client.models.generate_content.call_count == 1
    assert llm.LAST_USED_MODEL is None


def test_fallback_activation(fake_client):
    fake_client.models.generate_content.side_effect = [
        FakeAPIError(503),
        FakeAPIError(503),
        FakeAPIError(503),
        FakeResponse()
    ]

    with patch.object(llm, "get_client", return_value=fake_client):
        with patch.object(llm, "APIError", FakeAPIError):
            with patch.object(llm.time, "sleep"):
                with patch.object(
                    llm.random, "uniform", return_value=0.1
                ):
                    result = llm.call_llm("Test fallback")

    assert result == "Simulated successful response"
    assert fake_client.models.generate_content.call_count == 4
    assert llm.LAST_USED_MODEL == llm.FALLBACK_MODEL

    calls = fake_client.models.generate_content.call_args_list

    assert [call.kwargs["model"] for call in calls] == [
        llm.MODEL_NAME,
        llm.MODEL_NAME,
        llm.MODEL_NAME,
        llm.FALLBACK_MODEL
    ]
