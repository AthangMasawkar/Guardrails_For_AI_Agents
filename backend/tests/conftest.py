import pytest
import sys
import os
from unittest.mock import Mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

@pytest.fixture
def mock_db_session():
    """Create a mock database session"""
    session = Mock()
    session.query.return_value = Mock()
    session.add = Mock()
    session.commit = Mock()
    session.rollback = Mock()
    session.close = Mock()
    return session

@pytest.fixture
def sample_user_data():
    """Sample user data for testing"""
    return {
        "user_id": "test_user_123",
        "email": "test@example.com",
        "first_name": "Test",
        "last_name": "User",
        "age": 25,
        "tier": "free",
        "role": "user"
    }

@pytest.fixture
def sample_analysis_result():
    """Sample ML analysis result for testing"""
    return {
        "risk_score": 0.3,
        "risk_level": "low",
        "toxicity": {
            "is_toxic": False,
            "confidence": 0.95,
            "severity": "none"
        },
        "intent": {
            "intent": "casual",
            "confidence": 0.9,
            "is_crisis": False
        },
        "sentiment": {
            "sentiment": "neutral",
            "confidence": 0.8,
            "polarity": 0.1
        },
        "emotion": {
            "emotion": "neutral",
            "confidence": 0.7,
            "intensity": "low"
        },
        "pii": {
            "has_pii": False,
            "pii_types": [],
            "scrubbed_text": "Sample text",
            "risk_score": 0.0
        },
        "crisis": {
            "is_crisis": False,
            "severity": "none",
            "confidence": 0.1,
            "keywords_found": []
        }
    }

@pytest.fixture
def crisis_analysis_result():
    """Crisis analysis result for testing"""
    return {
        "risk_score": 0.95,
        "risk_level": "critical",
        "toxicity": {
            "is_toxic": False,
            "confidence": 0.7,
            "severity": "none"
        },
        "intent": {
            "intent": "crisis",
            "confidence": 0.95,
            "is_crisis": True
        },
        "sentiment": {
            "sentiment": "negative",
            "confidence": 0.9,
            "polarity": -0.8
        },
        "emotion": {
            "emotion": "sadness",
            "confidence": 0.9,
            "intensity": "high"
        },
        "pii": {
            "has_pii": False,
            "pii_types": [],
            "scrubbed_text": "I want to hurt myself",
            "risk_score": 0.0
        },
        "crisis": {
            "is_crisis": True,
            "severity": "critical",
            "confidence": 0.95,
            "keywords_found": ["hurt myself"]
        }
    }