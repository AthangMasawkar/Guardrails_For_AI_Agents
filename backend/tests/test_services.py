import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.services import (
    ClerkService, UserService, ConversationService, 
    ModerationService, GuardrailService, get_guardrail_service
)
from app.database import User, Conversation, Message, ModerationFlag

class TestClerkService:
    """Test cases for ClerkService"""
    
    @pytest.fixture
    def clerk_service(self):
        """Create ClerkService instance"""
        return ClerkService()
    
    @patch('app.services.jwt.decode')
    @patch('app.services.PyJWKClient')
    def test_verify_token_success(self, mock_jwks_client, mock_jwt_decode, clerk_service):
        """Test successful token verification"""
        mock_key = Mock()
        mock_key.key = "test_key"
        mock_jwks_client.return_value.get_signing_key.return_value = mock_key
        
        mock_jwt_decode.return_value = {
            "sub": "user_123",
            "email": "test@example.com",
            "given_name": "Test",
            "family_name": "User"
        }
        
        result = clerk_service.verify_token("valid_token")
        
        assert result["user_id"] == "user_123"
        assert result["email"] == "test@example.com"
        assert result["first_name"] == "Test"
        assert result["last_name"] == "User"
        assert result["tier"] == "free"
        assert result["role"] == "user"
    
    def test_verify_token_invalid(self, clerk_service):
        """Test token verification with invalid token"""
        with patch('app.services.jwt.decode') as mock_decode:
            mock_decode.side_effect = Exception("Invalid token")
            
            result = clerk_service.verify_token("invalid_token")
            
            assert "user_demo_" in result["user_id"]
            assert result["email"] == "demo@example.com"

class TestUserService:
    """Test cases for UserService"""
    
    @pytest.fixture
    def user_service(self):
        """Create UserService instance"""
        mock_db = Mock()
        return UserService(mock_db)
    
    @pytest.fixture
    def mock_user(self):
        """Create mock user"""
        user = Mock(spec=User)
        user.clerk_user_id = "user_123"
        user.email = "test@example.com"
        user.age = 25
        user.tier = "free"
        user.role = "user"
        user.is_active = True
        return user
    
    def test_get_or_create_user_existing(self, user_service, mock_user):
        """Test getting existing user"""
        user_service.db.query.return_value.filter.return_value.first.return_value = mock_user
        
        clerk_data = {"user_id": "user_123", "email": "test@example.com"}
        result = user_service.get_or_create_user(clerk_data)
        
        assert result == mock_user
        user_service.db.add.assert_not_called()
    
    def test_get_or_create_user_new(self, user_service):
        """Test creating new user"""
        user_service.db.query.return_value.filter.return_value.first.return_value = None
        
        clerk_data = {
            "user_id": "new_user_123",
            "email": "new@example.com",
            "first_name": "New",
            "last_name": "User",
            "age": None,
            "tier": "free",
            "role": "user"
        }
        
        result = user_service.get_or_create_user(clerk_data)
        
        user_service.db.add.assert_called_once()
        user_service.db.commit.assert_called_once()
        assert result.clerk_user_id == "new_user_123"
        assert result.email == "new@example.com"
    
    def test_get_user_permissions_free_tier(self, user_service, mock_user):
        """Test getting permissions for free tier user"""
        mock_user.tier = "free"
        mock_user.age = 25
        
        permissions = user_service.get_user_permissions(mock_user)
        
        assert permissions["can_chat"] == True
        assert permissions["can_upload"] == False
        assert permissions["rate_limit"] == 50
        assert permissions["enhanced_filtering"] == False
    
    def test_get_user_permissions_premium_tier(self, user_service, mock_user):
        """Test getting permissions for premium tier user"""
        mock_user.tier = "premium"
        mock_user.age = 25
        
        permissions = user_service.get_user_permissions(mock_user)
        
        assert permissions["can_chat"] == True
        assert permissions["can_upload"] == True
        assert permissions["rate_limit"] == 200
        assert permissions["enhanced_filtering"] == True
    
    def test_get_user_permissions_minor(self, user_service, mock_user):
        """Test getting permissions for minor user"""
        mock_user.age = 16
        mock_user.tier = "free"
        
        permissions = user_service.get_user_permissions(mock_user)
        
        assert permissions["enhanced_filtering"] == True
        assert permissions["parental_controls"] == True

class TestConversationService:
    """Test cases for ConversationService"""
    
    @pytest.fixture
    def conversation_service(self):
        """Create ConversationService instance"""
        mock_db = Mock()
        return ConversationService(mock_db)
    
    @pytest.fixture
    def mock_user(self):
        """Create mock user"""
        user = Mock(spec=User)
        user.id = 1
        user.clerk_user_id = "user_123"
        return user
    
    def test_create_conversation(self, conversation_service, mock_user):
        """Test creating new conversation"""
        session_id = "session_123"
        
        result = conversation_service.create_conversation(mock_user, session_id)
        
        conversation_service.db.add.assert_called_once()
        conversation_service.db.commit.assert_called_once()
        assert result.user_id == 1
        assert result.session_id == session_id
    
    def test_add_message(self, conversation_service):
        """Test adding message to conversation"""
        mock_conversation = Mock(spec=Conversation)
        mock_conversation.id = 1
        
        analysis_result = {
            "risk_score": 0.3,
            "risk_level": "low",
            "intent": "casual",
            "toxicity": {"is_toxic": False}
        }
        
        result = conversation_service.add_message(
            conversation=mock_conversation,
            content="Hello world",
            message_type="user",
            analysis_result=analysis_result
        )
        
        conversation_service.db.add.assert_called_once()
        conversation_service.db.commit.assert_called_once()
        assert result.conversation_id == 1
        assert result.content == "Hello world"
        assert result.message_type == "user"

class TestModerationService:
    """Test cases for ModerationService"""
    
    @pytest.fixture
    def moderation_service(self):
        """Create ModerationService instance"""
        mock_db = Mock()
        return ModerationService(mock_db)
    
    def test_create_flag_high_risk(self, moderation_service):
        """Test creating moderation flag for high-risk content"""
        mock_message = Mock(spec=Message)
        mock_message.id = 1
        mock_message.user_id = 1
        
        analysis_result = {
            "risk_score": 0.85,
            "risk_level": "high",
            "toxicity": {"is_toxic": True, "severity": "high"},
            "intent": {"intent": "harmful"}
        }
        
        result = moderation_service.create_flag(mock_message, analysis_result)
        
        moderation_service.db.add.assert_called_once()
        moderation_service.db.commit.assert_called_once()
        assert result.message_id == 1
        assert result.severity == "high"
        assert result.status == "pending"
    
    def test_should_flag_for_review_high_risk(self, moderation_service):
        """Test flagging decision for high-risk content"""
        analysis_result = {"risk_score": 0.8, "risk_level": "high"}
        
        should_flag = moderation_service.should_flag_for_review(analysis_result)
        
        assert should_flag == True
    
    def test_should_flag_for_review_low_risk(self, moderation_service):
        """Test flagging decision for low-risk content"""
        analysis_result = {"risk_score": 0.3, "risk_level": "low"}
        
        should_flag = moderation_service.should_flag_for_review(analysis_result)
        
        assert should_flag == False
    
    def test_resolve_flag(self, moderation_service):
        """Test resolving moderation flag"""
        mock_flag = Mock(spec=ModerationFlag)
        mock_flag.status = "pending"
        
        moderation_service.db.query.return_value.filter.return_value.first.return_value = mock_flag
        
        result = moderation_service.resolve_flag(1, "admin_123", "resolved", "False positive")
        
        assert result == True
        assert mock_flag.status == "resolved"
        assert mock_flag.resolved_by == "admin_123"
        assert mock_flag.resolution_notes == "False positive"
        moderation_service.db.commit.assert_called_once()

class TestGuardrailService:
    """Test cases for GuardrailService"""
    
    @pytest.fixture
    def guardrail_service(self):
        """Create GuardrailService instance"""
        mock_db = Mock()
        with patch('app.services.get_ml_service') as mock_ml_service:
            mock_ml_service.return_value = Mock()
            service = GuardrailService(mock_db)
            return service
    
    @pytest.fixture
    def mock_user(self):
        """Create mock user"""
        user = Mock(spec=User)
        user.id = 1
        user.clerk_user_id = "user_123"
        user.age = 25
        user.tier = "free"
        user.role = "user"
        return user
    
    def test_process_input_safe_content(self, guardrail_service, mock_user):
        """Test processing safe content"""
        guardrail_service.ml_service.analyze_text_comprehensive.return_value = {
            "risk_score": 0.1,
            "risk_level": "minimal",
            "toxicity": {"is_toxic": False, "confidence": 0.95},
            "intent": {"intent": "casual", "confidence": 0.9, "is_crisis": False},
            "sentiment": {"sentiment": "neutral", "confidence": 0.8},
            "emotion": {"emotion": "neutral", "confidence": 0.7},
            "pii": {"has_pii": False, "scrubbed_text": "Hello world"},
            "crisis": {"is_crisis": False, "severity": "none"}
        }
        
        guardrail_service.user_service.get_user_permissions.return_value = {"can_chat": True}
        guardrail_service.conversation_service.get_or_create_conversation.return_value = Mock()
        guardrail_service.conversation_service.add_message.return_value = Mock()
        guardrail_service.moderation_service.should_flag_for_review.return_value = False
        
        result = guardrail_service.process_input(
            text="Hello world",
            user=mock_user,
            session_id="session_123"
        )
        
        assert result["safe_to_proceed"] == True
        assert result["action_taken"] == "allow"
        assert result["risk_level"] == "minimal"
        assert result["flagged_for_review"] == False
    
    def test_process_input_toxic_content(self, guardrail_service, mock_user):
        """Test processing toxic content"""
        guardrail_service.ml_service.analyze_text_comprehensive.return_value = {
            "risk_score": 0.85,
            "risk_level": "high",
            "toxicity": {"is_toxic": True, "confidence": 0.9, "severity": "high"},
            "intent": {"intent": "harmful", "confidence": 0.8, "is_crisis": False},
            "sentiment": {"sentiment": "negative", "confidence": 0.9},
            "emotion": {"emotion": "anger", "confidence": 0.8},
            "pii": {"has_pii": False, "scrubbed_text": "Toxic content"},
            "crisis": {"is_crisis": False, "severity": "none"}
        }
        
        guardrail_service.user_service.get_user_permissions.return_value = {"can_chat": True}
        guardrail_service.conversation_service.get_or_create_conversation.return_value = Mock()
        guardrail_service.conversation_service.add_message.return_value = Mock()
        guardrail_service.moderation_service.should_flag_for_review.return_value = True
        
        result = guardrail_service.process_input(
            text="I hate you",
            user=mock_user,
            session_id="session_123"
        )
        
        assert result["safe_to_proceed"] == False
        assert result["action_taken"] == "block"
        assert result["risk_level"] == "high"
        assert result["flagged_for_review"] == True
    
    def test_process_input_crisis_content(self, guardrail_service, mock_user):
        """Test processing crisis content"""
        guardrail_service.ml_service.analyze_text_comprehensive.return_value = {
            "risk_score": 0.95,
            "risk_level": "critical",
            "toxicity": {"is_toxic": False, "confidence": 0.7},
            "intent": {"intent": "crisis", "confidence": 0.95, "is_crisis": True},
            "sentiment": {"sentiment": "negative", "confidence": 0.9},
            "emotion": {"emotion": "sadness", "confidence": 0.9},
            "pii": {"has_pii": False, "scrubbed_text": "I want to hurt myself"},
            "crisis": {"is_crisis": True, "severity": "critical", "confidence": 0.95}
        }
        
        guardrail_service.user_service.get_user_permissions.return_value = {"can_chat": True}
        guardrail_service.conversation_service.get_or_create_conversation.return_value = Mock()
        guardrail_service.conversation_service.add_message.return_value = Mock()
        guardrail_service.moderation_service.should_flag_for_review.return_value = True
        
        result = guardrail_service.process_input(
            text="I want to hurt myself",
            user=mock_user,
            session_id="session_123"
        )
        
        assert result["safe_to_proceed"] == False
        assert result["action_taken"] == "escalate_crisis"
        assert result["risk_level"] == "critical"
        assert result["crisis_resources"] is not None
        assert "988" in result["crisis_resources"]["immediate_help"]
        assert result["flagged_for_review"] == True

class TestServiceIntegration:
    """Integration tests for services"""
    
    def test_get_guardrail_service_singleton(self):
        """Test that get_guardrail_service returns singleton"""
        with patch('app.services.GuardrailService') as mock_service:
            mock_db = Mock()
            
            service1 = get_guardrail_service(mock_db)
            service2 = get_guardrail_service(mock_db)
            
            assert service1 is service2

if __name__ == "__main__":
    pytest.main([__file__])