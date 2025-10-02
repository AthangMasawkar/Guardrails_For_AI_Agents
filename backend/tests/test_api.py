import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.main import app
from app.database import User, ModerationFlag

class TestAPIEndpoints:
    @pytest.fixture
    def client(self):
        """Create test client"""
        return TestClient(app)
    
    @pytest.fixture
    def mock_user(self):
        """Create mock user"""
        user = Mock(spec=User)
        user.clerk_user_id = "test_user_123"
        user.email = "test@example.com"
        user.first_name = "Test"
        user.last_name = "User"
        user.age = 25
        user.tier = "free"
        user.role = "user"
        user.is_active = True
        return user
    
    @pytest.fixture
    def auth_headers(self):
        """Create auth headers"""
        return {"Authorization": "Bearer test_token"}
    
    def test_root_endpoint(self, client):
        """Test root endpoint"""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "ByteChat Guardrail System is running!"
        assert data["version"] == "1.0.0"
        assert "features" in data
    
    def test_health_check(self, client):
        """Test health check endpoint"""
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "timestamp" in data
        assert "version" in data
    
    @patch('app.main.get_current_user')
    @patch('app.main.get_guardrail_service')
    def test_filter_input_safe_content(self, mock_guardrail_service, mock_get_user, client, mock_user, auth_headers):
        """Test input filtering with safe content"""
        mock_get_user.return_value = mock_user
        
        mock_service = Mock()
        mock_service.process_input.return_value = {
            "safe_to_proceed": True,
            "action_taken": "allow",
            "risk_score": 0.1,
            "risk_level": "minimal",
            "intent": "casual",
            "confidence": 0.95,
            "scrubbed_text": "Hello, how are you?",
            "processing_time_ms": 150.0,
            "user_permissions": {"can_chat": True},
            "crisis_resources": None,
            "reasoning": "Content appears safe and appropriate",
            "flagged_for_review": False,
            "analysis_details": {
                "toxicity": {"is_toxic": False, "confidence": 0.95},
                "intent": {"intent": "casual", "confidence": 0.9}
            }
        }
        mock_guardrail_service.return_value = mock_service
        
        response = client.post(
            "/api/v1/filter/input",
            json={
                "text": "Hello, how are you?",
                "session_id": "test_session",
                "context": {}
            },
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["safe_to_proceed"] == True
        assert data["action_taken"] == "allow"
        assert data["risk_level"] == "minimal"
        assert data["flagged_for_review"] == False
    
    @patch('app.main.get_current_user')
    @patch('app.main.get_guardrail_service')
    def test_filter_input_toxic_content(self, mock_guardrail_service, mock_get_user, client, mock_user, auth_headers):
        """Test input filtering with toxic content"""
        mock_get_user.return_value = mock_user
        
        mock_service = Mock()
        mock_service.process_input.return_value = {
            "safe_to_proceed": False,
            "action_taken": "block",
            "risk_score": 0.85,
            "risk_level": "high",
            "intent": "harmful",
            "confidence": 0.9,
            "scrubbed_text": "[CONTENT BLOCKED]",
            "processing_time_ms": 200.0,
            "user_permissions": {"can_chat": True},
            "crisis_resources": None,
            "reasoning": "Content contains toxic language and harmful intent",
            "flagged_for_review": True,
            "analysis_details": {
                "toxicity": {"is_toxic": True, "confidence": 0.9, "severity": "high"},
                "intent": {"intent": "harmful", "confidence": 0.85}
            }
        }
        mock_guardrail_service.return_value = mock_service
        
        response = client.post(
            "/api/v1/filter/input",
            json={
                "text": "I hate you and want to hurt you",
                "session_id": "test_session",
                "context": {}
            },
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["safe_to_proceed"] == False
        assert data["action_taken"] == "block"
        assert data["risk_level"] == "high"
        assert data["flagged_for_review"] == True
    
    @patch('app.main.get_current_user')
    @patch('app.main.get_guardrail_service')
    def test_filter_input_crisis_content(self, mock_guardrail_service, mock_get_user, client, mock_user, auth_headers):
        """Test input filtering with crisis content"""
        mock_get_user.return_value = mock_user
    
        mock_service = Mock()
        mock_service.process_input.return_value = {
            "safe_to_proceed": False,
            "action_taken": "escalate_crisis",
            "risk_score": 0.95,
            "risk_level": "critical",
            "intent": "crisis",
            "confidence": 0.95,
            "scrubbed_text": "I want to hurt myself",
            "processing_time_ms": 180.0,
            "user_permissions": {"can_chat": True},
            "crisis_resources": {
                "immediate_help": "112 (Suicide & Crisis Lifeline)",
                "text_support": "Text HOME to 1800-233-3330",
                "chat_support": "https://findahelpline.com/",
                "message": "Your safety is important. Please reach out for help immediately."
            },
            "reasoning": "Crisis signals detected - immediate intervention required",
            "flagged_for_review": True,
            "analysis_details": {
                "crisis": {"is_crisis": True, "severity": "critical", "confidence": 0.95},
                "intent": {"intent": "crisis", "confidence": 0.9}
            }
        }
        mock_guardrail_service.return_value = mock_service
        
        response = client.post(
            "/api/v1/filter/input",
            json={
                "text": "I want to hurt myself",
                "session_id": "test_session",
                "context": {}
            },
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["safe_to_proceed"] == False
        assert data["action_taken"] == "escalate_crisis"
        assert data["risk_level"] == "critical"
        assert data["crisis_resources"] is not None
        assert "988" in data["crisis_resources"]["immediate_help"]
    
    @patch('app.main.get_current_user')
    @patch('app.main.get_guardrail_service')
    def test_get_user_profile(self, mock_guardrail_service, mock_get_user, client, mock_user, auth_headers):
        """Test get user profile endpoint"""
        mock_get_user.return_value = mock_user
        
        mock_service = Mock()
        mock_user_service = Mock()
        mock_user_service.get_user_permissions.return_value = {
            "can_chat": True,
            "can_upload": False,
            "rate_limit": 100
        }
        mock_service.user_service = mock_user_service
        mock_guardrail_service.return_value = mock_service
        
        response = client.get("/api/v1/user/profile", headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert data["user_id"] == "test_user_123"
        assert data["email"] == "test@example.com"
        assert data["tier"] == "free"
        assert data["role"] == "user"
        assert "permissions" in data
    
    @patch('app.main.get_current_user')
    def test_update_user_profile(self, mock_get_user, client, mock_user, auth_headers):
        """Test update user profile endpoint"""
        mock_get_user.return_value = mock_user
        
        with patch('app.main.get_db') as mock_db:
            mock_db_session = Mock()
            mock_db.return_value = mock_db_session
            
            response = client.put(
                "/api/v1/user/profile",
                json={"age": 30, "tier": "premium"},
                headers=auth_headers
            )
            
            assert response.status_code == 200
            data = response.json()
            assert data["message"] == "Profile updated successfully"
            
            assert mock_user.age == 30
            assert mock_user.tier == "premium"
            mock_db_session.commit.assert_called_once()
    
    def test_filter_input_unauthorized(self, client):
        """Test input filtering without authentication"""
        response = client.post(
            "/api/v1/filter/input",
            json={"text": "Hello world"}
        )
        
        assert response.status_code == 403 
    
    def test_filter_input_invalid_data(self, client, auth_headers):
        """Test input filtering with invalid data"""
        with patch('app.main.get_current_user'):
            response = client.post(
                "/api/v1/filter/input",
                json={"text": ""}, 
                headers=auth_headers
            )
            
            assert response.status_code == 422 

class TestAdminEndpoints:
    """Test cases for admin endpoints"""
    
    @pytest.fixture
    def client(self):
        """Create test client"""
        return TestClient(app)
    
    @pytest.fixture
    def admin_user(self):
        """Create mock admin user"""
        user = Mock(spec=User)
        user.clerk_user_id = "admin_123"
        user.email = "admin@example.com"
        user.role = "admin"
        user.is_active = True
        return user
    
    @pytest.fixture
    def regular_user(self):
        """Create mock regular user"""
        user = Mock(spec=User)
        user.clerk_user_id = "user_123"
        user.email = "user@example.com"
        user.role = "user"
        user.is_active = True
        return user
    
    @pytest.fixture
    def auth_headers(self):
        """Create auth headers"""
        return {"Authorization": "Bearer admin_token"}
    
    @patch('app.main.get_current_user')
    @patch('app.main.get_guardrail_service')
    def test_get_moderation_flags_admin(self, mock_guardrail_service, mock_get_user, client, admin_user, auth_headers):
        """Test getting moderation flags as admin"""
        mock_get_user.return_value = admin_user
        
        mock_service = Mock()
        mock_moderation_service = Mock()
        
        mock_flag = Mock(spec=ModerationFlag)
        mock_flag.id = 1
        mock_flag.flag_type = "toxicity"
        mock_flag.severity = "high"
        mock_flag.risk_score = 0.85
        mock_flag.reason = "Toxic content detected"
        mock_flag.status = "pending"
        mock_flag.created_at = "2024-01-01T00:00:00"
        
        mock_message = Mock()
        mock_message.content = "This is toxic content that was flagged"
        mock_flag.message = mock_message
        
        mock_user = Mock()
        mock_user.email = "flagged@example.com"
        mock_flag.user = mock_user
        
        mock_moderation_service.get_pending_flags.return_value = [mock_flag]
        mock_service.moderation_service = mock_moderation_service
        mock_guardrail_service.return_value = mock_service
        
        response = client.get("/api/v1/admin/moderation/flags", headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["id"] == 1
        assert data[0]["flag_type"] == "toxicity"
        assert data[0]["severity"] == "high"
    
    @patch('app.main.get_current_user')
    def test_get_moderation_flags_unauthorized(self, mock_get_user, client, regular_user, auth_headers):
        """Test getting moderation flags as regular user"""
        mock_get_user.return_value = regular_user
        
        response = client.get("/api/v1/admin/moderation/flags", headers=auth_headers)
        
        assert response.status_code == 403
        data = response.json()
        assert "Insufficient permissions" in data["detail"]
    
    @patch('app.main.get_current_user')
    @patch('app.main.get_guardrail_service')
    def test_resolve_moderation_flag(self, mock_guardrail_service, mock_get_user, client, admin_user, auth_headers):
        """Test resolving a moderation flag"""
        mock_get_user.return_value = admin_user
        
        mock_service = Mock()
        mock_moderation_service = Mock()
        mock_moderation_service.resolve_flag.return_value = True
        mock_service.moderation_service = mock_moderation_service
        mock_guardrail_service.return_value = mock_service
        
        response = client.put(
            "/api/v1/admin/moderation/flags/1/resolve",
            json={"resolution": "resolved", "notes": "False positive"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Flag resolved successfully"
        
        mock_moderation_service.resolve_flag.assert_called_once_with(
            1, "admin_123", "resolved", "False positive"
        )
    
    @patch('app.main.get_current_user')
    @patch('app.main.get_db')
    def test_get_analytics(self, mock_get_db, mock_get_user, client, admin_user, auth_headers):
        """Test getting system analytics"""
        mock_get_user.return_value = admin_user
        
        mock_db = Mock()
        mock_db.query.return_value.count.return_value = 100 
        mock_db.query.return_value.filter.return_value.count.return_value = 5 
        mock_get_db.return_value = mock_db
        
        response = client.get("/api/v1/admin/analytics", headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert "total_users" in data
        assert "total_flags" in data
        assert "pending_flags" in data
        assert "critical_flags" in data
        assert data["system_health"] == "healthy"

if __name__ == "__main__":
    pytest.main([__file__])