from cortex.privacy.exclusions import ExclusionEngine


def test_app_exclusion_blocks_before_capture() -> None:
    engine = ExclusionEngine(
        blocked_apps={"keepass"},
        blocked_domains={"bank.example"},
    )

    result = engine.check("KeePass.exe", None)

    assert result.blocked is True
    assert result.reason == "app"


def test_domain_exclusion_blocks_before_capture() -> None:
    engine = ExclusionEngine(
        blocked_apps={"keepass"},
        blocked_domains={"bank.example"},
    )

    result = engine.check("Chrome.exe", "https://bank.example/account")

    assert result.blocked is True
    assert result.reason == "domain"


def test_allowed_activity_passes() -> None:
    engine = ExclusionEngine(
        blocked_apps={"keepass"},
        blocked_domains={"bank.example"},
    )

    assert engine.check("Code.exe", "https://docs.example.test").blocked is False
