from app.max_integration import MAX_CAPTAIN_BUTTONS_SUPPORTED, max_captain_delivery_payload


def test_max_captain_delivery_uses_text_secure_links_until_buttons_are_verified():
    assert MAX_CAPTAIN_BUTTONS_SUPPORTED is False
    assert max_captain_delivery_payload("confirm: https://example.test/action") == {
        "text": "confirm: https://example.test/action"
    }
