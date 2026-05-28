from backend.app.core.middleware import PIISanitizer

def test_pii_sanitization_and_rehydration():
    sanitizer = PIISanitizer()
    original_text = "Patient email is test@domain.com and phone number is 555-019-9234. Please contact immediately."
    
    # Sanitize
    sanitized, mapping = sanitizer.sanitize(original_text)
    
    assert "[EMAIL_1]" in sanitized
    assert "[PHONE_1]" in sanitized
    assert "test@domain.com" not in sanitized
    assert "555-019-9234" not in sanitized
    
    # Rehydrate
    rehydrated = sanitizer.rehydrate(sanitized, mapping)
    assert rehydrated == original_text
