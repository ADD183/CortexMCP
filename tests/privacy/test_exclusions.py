from cortex.privacy.exclusions import ExclusionEngine


def test_process_name_stem_is_matched_exactly_and_case_insensitively() -> None:
    engine = ExclusionEngine(
        blocked_apps={"keepassxc"},
        blocked_domains=(),
        blocked_domain_substrings=(),
        blocked_title_keywords=(),
    )

    assert engine.check("KEEPASSXC.EXE", None).reason == "app"
    assert engine.check("notkeepassxc.exe", None).blocked is False


def test_domain_matches_only_exact_host_or_dot_boundary_suffix() -> None:
    engine = ExclusionEngine(
        blocked_apps=(),
        blocked_domains={"chase.com"},
        blocked_domain_substrings=(),
        blocked_title_keywords=(),
    )

    assert engine.check("Chrome.exe", "https://chase.com/account").reason == "domain"
    assert engine.check("Chrome.exe", "https://portal.chase.com").reason == "domain"
    assert engine.check("Chrome.exe", "https://purchase.com").blocked is False


def test_health_portal_substrings_and_private_titles_are_excluded() -> None:
    engine = ExclusionEngine(
        blocked_apps=(),
        blocked_domains=(),
        blocked_domain_substrings={"mychart", "patientportal"},
        blocked_title_keywords=(),
    )

    assert engine.check(
        "chrome.exe",
        "https://regional-mychart.example",
    ).reason == "domain"
    assert engine.check("chrome.exe", None, "Docs - InPrivate").reason == "private_mode"
    assert engine.check(
        "chrome.exe",
        None,
        "Docs - Incognito",
    ).reason == "private_mode"


def test_title_fallback_uses_whole_word_keywords_and_blocklist_patterns() -> None:
    import re

    engine = ExclusionEngine(
        blocked_apps=(),
        blocked_domains={"chase.com"},
        blocked_domain_substrings=(),
        blocked_title_keywords={"chase"},
    )
    blocklist_pattern = re.compile(r"(?<!\w)acme labs(?!\w)", re.IGNORECASE)

    assert engine.check("chrome.exe", None, "Chase account").reason == "title_keyword"
    assert engine.check("chrome.exe", None, "Purchase history").blocked is False
    assert engine.check(
        "chrome.exe",
        None,
        "Acme Labs - Project",
        (blocklist_pattern,),
    ).reason == "blocklist"


def test_default_exclusion_lists_include_approved_categories() -> None:
    engine = ExclusionEngine()

    assert "keepassxc" in engine.blocked_apps
    assert "chase.com" in engine.blocked_domains
    assert "practo.com" in engine.blocked_domains
    assert "mychart" in engine.blocked_domain_substrings
    assert engine.check("chrome.exe", None, "Gmail inbox").reason == "title_keyword"
