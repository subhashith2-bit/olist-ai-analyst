from report.config import load_config


def test_load_config():
    config = load_config()

    # Check required configuration sections
    assert "anomaly" in config
    assert "report" in config
    assert "llm" in config

    # Check anomaly settings
    assert config["anomaly"]["window"] == 6
    assert config["anomaly"]["threshold"] == 3.5

    # Check LLM setting
    assert isinstance(config["llm"]["enabled"], bool)

    # Check report filenames
    assert config["report"]["markdown_filename"].endswith(".md")
    assert config["report"]["json_filename"].endswith(".json")