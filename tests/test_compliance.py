"""
Test compliance layer for WhatsApp Bot v2026
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch


class TestConsentValidation:
    """Test UU PDP consent validation"""
    
    def test_consent_affirmative_patterns(self):
        """Test affirmative consent detection"""
        from app.utils.validators import is_consent_affirmative
        
        affirmative = ["setuju", "iya", "ya", "oke", "ok", "yes", "agree"]
        for text in affirmative:
            assert is_consent_affirmative(text) == True
            assert is_consent_affirmative(text.upper()) == True
        
        negative = ["batal", "tidak", "no", "stop"]
        for text in negative:
            assert is_consent_affirmative(text) == False
    
    def test_consent_negative_patterns(self):
        """Test consent refusal detection"""
        from app.utils.validators import is_consent_negative
        
        negative = ["batal", "tidak", "ga", "gak", "no", "cancel", "stop", "berhenti"]
        for text in negative:
            assert is_consent_negative(text) == True
            assert is_consent_negative(text.upper()) == True
        
        affirmative = ["setuju", "iya", "ya"]
        for text in affirmative:
            assert is_consent_negative(text) == False


class TestFrustrationDetection:
    """Test frustration signal detection"""
    
    def test_all_caps_detection(self):
        """Test all caps (shouting) detection"""
        from app.utils.validators import detect_frustration_signals
        
        is_frustrated, signals = detect_frustration_signals("SAYA MAU BICARA OPERATOR!!!")
        assert "all_caps" in signals
    
    def test_frustration_keywords(self):
        """Test frustration keyword detection"""
        from app.utils.validators import detect_frustration_signals
        
        keywords = ["operator", "human", "manual", "lambat", "error", "kecewa"]
        for keyword in keywords:
            is_frustrated, signals = detect_frustration_signals(f"Saya {keyword}")
            assert any(keyword in s for s in signals)
    
    def test_repeated_punctuation(self):
        """Test repeated punctuation detection"""
        from app.utils.validators import detect_frustration_signals
        
        is_frustrated, signals = detect_frustration_signals("Kapan dibalas???")
        assert "repeated_punctuation" in signals


class TestInputSanitization:
    """Test input sanitization"""
    
    def test_max_length_truncation(self):
        """Test max length truncation"""
        from app.utils.validators import sanitize_input
        
        long_text = "a" * 2000
        result = sanitize_input(long_text, max_length=1000)
        assert len(result) <= 1000
    
    def test_null_byte_removal(self):
        """Test null byte removal"""
        from app.utils.validators import sanitize_input
        
        text_with_null = "hello\x00world"
        result = sanitize_input(text_with_null)
        assert "\x00" not in result
    
    def test_whitespace_stripping(self):
        """Test whitespace stripping"""
        from app.utils.validators import sanitize_input
        
        text = "  hello world  \n\t"
        result = sanitize_input(text)
        assert result == "hello world"


class Test24HourWindow:
    """Test Meta 24-hour window compliance"""
    
    @pytest.mark.asyncio
    async def test_within_window(self):
        """Test conversation within 24-hour window"""
        from app.db.models import Conversation
        
        conv = Conversation()
        conv.last_message_at = datetime.utcnow() - timedelta(hours=12)
        
        assert conv.is_within_24h_window() == True
        assert conv.can_send_freeform() == True
    
    @pytest.mark.asyncio
    async def test_outside_window(self):
        """Test conversation outside 24-hour window"""
        from app.db.models import Conversation
        
        conv = Conversation()
        conv.last_message_at = datetime.utcnow() - timedelta(hours=30)
        
        assert conv.is_within_24h_window() == False
        assert conv.can_send_freeform() == False
    
    @pytest.mark.asyncio
    async def test_no_last_message(self):
        """Test conversation with no last message"""
        from app.db.models import Conversation
        
        conv = Conversation()
        conv.last_message_at = None
        
        assert conv.is_within_24h_window() == False


class TestDataRetention:
    """Test UU PDP data retention compliance"""
    
    def test_user_consent_expiry(self):
        """Test consent expiry after 30 days"""
        from app.db.models import User
        from datetime import timedelta
        
        user = User()
        user.consent_granted = True
        user.consent_timestamp = datetime.utcnow() - timedelta(days=31)
        
        # Should be expired
        assert user.is_consent_valid() == False
    
    def test_active_consent(self):
        """Test active consent within retention period"""
        from app.db.models import User
        from datetime import timedelta
        
        user = User()
        user.consent_granted = True
        user.consent_timestamp = datetime.utcnow() - timedelta(days=15)
        
        # Should still be valid
        assert user.is_consent_valid() == True


class TestRateLimiting:
    """Test rate limiting functionality"""
    
    def test_rate_limit_validation(self):
        """Test rate limit configuration validation"""
        from config import Settings
        from pydantic import ValidationError
        
        # Valid rate limit
        assert Settings.model_construct(
            rate_limit_messages_per_hour=20
        ).rate_limit_messages_per_hour == 20
        
        # Too high
        with pytest.raises(ValueError):
            Settings.model_construct(rate_limit_messages_per_hour=150)
        
        # Too low
        with pytest.raises(ValueError):
            Settings.model_construct(rate_limit_messages_per_hour=0)
