
from types import SimpleNamespace
from unittest.mock import Mock

from src import llm


def test_fallback_model_call(monkeypatch):
    mock_api = Mock()

    mock_api.return_value = SimpleNamespace(
        text="FALLBACK MODEL WORKS"
    )

    fake_client = SimpleNamespace(
        models=SimpleNamespace(
            generate_content=mock_api
        )
    )

    monkeypatch.setattr(
        llm,
        "get_client",
        lambda: fake_client
    )

    result = llm.call_fallback("Reply with exactly: OK")

    assert result == "FALLBACK MODEL WORKS"
    assert llm.LAST_USED_MODEL == llm.FALLBACK_MODEL
    mock_api.assert_called_once()
