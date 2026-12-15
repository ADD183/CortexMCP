from cortex.config import Settings
from cortex.privacy.exclusions import (
    DEFAULT_BLOCKED_APPS,
    DEFAULT_BLOCKED_DOMAIN_SUBSTRINGS,
    DEFAULT_BLOCKED_DOMAINS,
    DEFAULT_BLOCKED_TITLE_KEYWORDS,
)


def test_settings_load_privacy_exclusion_defaults(monkeypatch) -> None:
    for key in (
        "CORTEX_BLOCKED_APPS",
        "CORTEX_BLOCKED_DOMAINS",
        "CORTEX_BLOCKED_DOMAIN_SUBSTRINGS",
        "CORTEX_BLOCKED_TITLE_KEYWORDS",
    ):
        monkeypatch.delenv(key, raising=False)

    settings = Settings(_env_file=None)

    assert tuple(settings.blocked_apps) == DEFAULT_BLOCKED_APPS
    assert tuple(settings.blocked_domains) == DEFAULT_BLOCKED_DOMAINS
    assert tuple(settings.blocked_domain_substrings) == (
        DEFAULT_BLOCKED_DOMAIN_SUBSTRINGS
    )
    assert tuple(settings.blocked_title_keywords) == DEFAULT_BLOCKED_TITLE_KEYWORDS


def test_tier2_inference_is_disabled_by_default_and_configurable(monkeypatch) -> None:
    monkeypatch.delenv("CORTEX_TIER2_ENABLED", raising=False)
    assert Settings(_env_file=None).tier2_enabled is False

    monkeypatch.setenv("CORTEX_TIER2_ENABLED", "true")
    assert Settings(_env_file=None).tier2_enabled is True


def test_mcp_user_profile_is_unset_by_default_and_configurable(monkeypatch) -> None:
    monkeypatch.delenv("CORTEX_MCP_USER_ID", raising=False)
    assert Settings(_env_file=None).mcp_user_id is None

    monkeypatch.setenv("CORTEX_MCP_USER_ID", "aryan")
    assert Settings(_env_file=None).mcp_user_id == "aryan"
