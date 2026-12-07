import re

from cortex.privacy.redaction import redact_sensitive_text


def test_redacts_50_style_synthetic_secrets_without_leaking_values() -> None:
    for index in range(50):
        text = (
            f"user{index}@example.test "
            f"+91 9876543210 "
            f"ABCDE1234F "
            f"eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.signature "
            f"api_key=SECRET{index}"
        )
        result = redact_sensitive_text(text)

        assert f"user{index}@example.test" not in result.text
        assert "9876543210" not in result.text
        assert f"SECRET{index}" not in result.text
        assert sum(result.rule_counts.values()) >= 4


def test_card_redaction_requires_luhn_valid_card() -> None:
    valid = redact_sensitive_text("4111 1111 1111 1111")
    invalid = redact_sensitive_text("4111 1111 1111 1112")

    assert "[REDACTED]" in valid.text
    assert "4111 1111 1111 1112" in invalid.text


def test_private_key_block_is_fully_removed() -> None:
    result = redact_sensitive_text(
        "-----BEGIN PRIVATE KEY-----PRIVATE-DATA-----END PRIVATE KEY-----"
    )

    assert "PRIVATE-DATA" not in result.text
    assert result.rule_counts["private_key"] == 1


def test_blocklisted_client_name_is_redacted_without_recording_the_value() -> None:
    pattern = re.compile(r"(?<!\w)acme labs(?!\w)", re.IGNORECASE)

    result = redact_sensitive_text(
        "Reviewed the Acme Labs integration",
        blocklist_patterns=(pattern,),
    )

    assert result.text == "Reviewed the [REDACTED] integration"
    assert result.rule_counts == {"client_company": 1}
