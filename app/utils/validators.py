"""
Input validation utilities for WhatsApp Bot v2026
"""

import re
import phonenumbers
from typing import Optional, Tuple


def validate_phone_number(phone: str) -> bool:
    """Validate phone number format"""
    try:
        parsed = phonenumbers.parse(phone, None)
        return phonenumbers.is_valid_number(parsed)
    except Exception:
        return False


def validate_email(email: str) -> bool:
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


def sanitize_input(text: str, max_length: int = 1000) -> str:
    """Sanitize user input to prevent injection attacks"""
    if not text:
        return ""
    
    # Truncate to max length
    text = text[:max_length]
    
    # Remove null bytes
    text = text.replace('\x00', '')
    
    # Strip leading/trailing whitespace
    text = text.strip()
    
    return text


def detect_profanity(text: str) -> bool:
    """Detect potential profanity in message"""
    # Basic profanity keywords (Indonesian & English)
    profanity_patterns = [
        r'\b(anj|ngent|kont|memek|tai|bangsat|brengsek)\b',
        r'\b(fuck|shit|damn|bitch|asshole)\b',
    ]
    
    text_lower = text.lower()
    for pattern in profanity_patterns:
        if re.search(pattern, text_lower, re.IGNORECASE):
            return True
    
    return False


def detect_frustration_signals(text: str) -> Tuple[bool, list]:
    """
    Detect frustration signals in message
    Returns: (is_frustrated, list of detected signals)
    """
    signals = []
    text_upper = text.upper()
    text_lower = text.lower()
    
    # All caps (shouting)
    if text.isupper() and len(text) > 5:
        signals.append("all_caps")
    
    # Repeated punctuation
    if re.search(r'[!?]{3,}', text):
        signals.append("repeated_punctuation")
    
    # Frustration keywords
    frustration_keywords = [
        "operator", "human", "manual", "orang", "asli",
        "bodoh", "lambat", "lama", "tidak bisa", "error",
        "komplain", " complaint", "buruk", "kecewa"
    ]
    
    for keyword in frustration_keywords:
        if keyword in text_lower:
            signals.append(f"keyword:{keyword}")
            break
    
    # Question marks indicating confusion
    if text.count('?') >= 2:
        signals.append("multiple_questions")
    
    return len(signals) > 0, signals


def extract_name(text: str) -> Optional[str]:
    """Extract potential name from text"""
    # Look for common name patterns after "nama saya", "saya", etc.
    patterns = [
        r'(?:nama\s+(?:saya|aku|gw|gue)\s*[:\-]?\s*)([A-Za-z\s]+)',
        r'(?:saya|aku|gw|gue)\s+([A-Za-z]+)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = match.group(1).strip()
            # Validate it's a reasonable name (not too long, no numbers)
            if len(name) < 50 and not any(c.isdigit() for c in name):
                return name.title()
    
    return None


def extract_location(text: str) -> Optional[str]:
    """Extract potential location from text"""
    # Look for location patterns after "dari", "lokasi", "alamat", etc.
    patterns = [
        r'(?:dari|lokasi|alamat|tinggal\s+di)\s*[:\-]?\s*([A-Za-z\s,]+)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            location = match.group(1).strip()
            if len(location) < 100:
                return location.title()
    
    return None


def is_consent_affirmative(text: str) -> bool:
    """Check if text indicates consent agreement"""
    affirmative_patterns = [
        r'^setuju$',
        r'^iya$',
        r'^ya$',
        r'^oke$',
        r'^ok$',
        r'^yes$',
        r'^agree$',
    ]
    
    text_clean = text.strip().lower()
    for pattern in affirmative_patterns:
        if re.match(pattern, text_clean):
            return True
    
    return False


def is_consent_negative(text: str) -> bool:
    """Check if text indicates consent refusal"""
    negative_patterns = [
        r'^batal$',
        r'^tidak$',
        r'^ga$',
        r'^gak$',
        r'^no$',
        r'^cancel$',
        r'^stop$',
        r'^berhenti$',
    ]
    
    text_clean = text.strip().lower()
    for pattern in negative_patterns:
        if re.match(pattern, text_clean):
            return True
    
    return False
