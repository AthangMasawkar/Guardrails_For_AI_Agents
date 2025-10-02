from typing import Dict, List, Optional, Any
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import uuid
import logging
import json
from .database import User, Conversation, Message, ModerationFlag, SystemLog, get_db
from .ml_models import get_ml_service
import requests
import os
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

class ClerkService:
    """Service for Clerk authentication integration"""
    
    def __init__(self):
        self.clerk_secret_key = os.getenv("CLERK_SECRET_KEY")
        self.clerk_api_url = "https://api.clerk.dev/v1"
    
    def verify_token(self, token: str) -> Dict:
        """Verify Clerk JWT token and get user data"""
        try:
            import jwt
            from jwt import PyJWKClient
        except ImportError as e:
            logger.error(f"JWT library not available: {str(e)}")
            raise ValueError("JWT library not available. Please install PyJWT.")
        
        if not self.clerk_secret_key:
            logger.error("CLERK_SECRET_KEY not configured")
            raise ValueError("Clerk authentication not properly configured")
        
        try:
            jwks_url = "https://settled-ox-6.clerk.accounts.dev/.well-known/jwks.json"
            logger.info(f"Using JWKS URL: {jwks_url}")
            jwks_client = PyJWKClient(jwks_url)
            
            unverified_header = jwt.get_unverified_header(token)
            logger.info(f"Token header: {unverified_header}")
            key = jwks_client.get_signing_key(unverified_header['kid'])
            
            decoded_token = jwt.decode(
                token,
                key.key,
                algorithms=["RS256"],
                options={"verify_exp": True, "verify_aud": False}
            )
            
            logger.info(f"Decoded token keys: {list(decoded_token.keys())}")
            logger.info(f"Full decoded token: {decoded_token}")
            
            user_id = decoded_token.get("sub") or decoded_token.get("user_id")
            
            email = None
            if "email" in decoded_token:
                email = decoded_token["email"]
            elif "email_addresses" in decoded_token:
                email_addresses = decoded_token["email_addresses"]
                if isinstance(email_addresses, list) and len(email_addresses) > 0:
                    if isinstance(email_addresses[0], dict):
                        email = email_addresses[0].get("email_address")
                    else:
                        email = email_addresses[0]
            elif "primary_email_address_id" in decoded_token and "email_addresses" in decoded_token:
                primary_id = decoded_token["primary_email_address_id"]
                for addr in decoded_token.get("email_addresses", []):
                    if isinstance(addr, dict) and addr.get("id") == primary_id:
                        email = addr.get("email_address")
                        break
            
            if not email:
                email = (decoded_token.get("email_address") or 
                        decoded_token.get("primary_email") or
                        decoded_token.get("username"))
            
            first_name = decoded_token.get("given_name") or decoded_token.get("first_name", "")
            last_name = decoded_token.get("family_name") or decoded_token.get("last_name", "")
            
            logger.info(f"Extracted user data - ID: {user_id}, Email: {email}, Name: {first_name} {last_name}")
            
            if not user_id:
                raise ValueError("User ID not found in token")
            
            if not email:
                logger.warning("Email not found in token, using user_id as email fallback")
                email = f"{user_id}@clerk.local"
            
            return {
                "user_id": user_id,
                "email": email,
                "first_name": first_name,
                "last_name": last_name,
                "age": None,
                "tier": "free",
                "role": "user"
            }
            
        except jwt.ExpiredSignatureError:
            logger.error("Token has expired")
            raise ValueError("Token has expired")
        except jwt.InvalidTokenError as e:
            logger.error(f"Invalid token: {str(e)}")
            raise ValueError("Invalid authentication token")
        except Exception as e:
            logger.error(f"Clerk token verification failed: {str(e)}")
            raise ValueError(f"Authentication failed: {str(e)}")
    
    def get_user_metadata(self, user_id: str) -> Dict:
        """Get additional user metadata from Clerk"""
        try:
            return {
                "age": 25,
                "tier": "free",
                "preferences": {
                    "content_filtering": "standard",
                    "crisis_support": True
                }
            }
        except Exception as e:
            logger.error(f"Failed to get user metadata: {str(e)}")
            return {}

class UserService:
    """Service for user management"""
    
    def __init__(self, db: Session):
        self.db = db
        self.clerk_service = ClerkService()
    
    def get_or_create_user(self, clerk_user_data: Dict) -> User:
        """Get existing user or create new one"""
        try:
            user = self.db.query(User).filter(
                User.clerk_user_id == clerk_user_data["user_id"]
            ).first()
            
            if user:
                user.email = clerk_user_data["email"]
                user.first_name = clerk_user_data.get("first_name")
                user.last_name = clerk_user_data.get("last_name")
                user.age = clerk_user_data.get("age")
                user.tier = clerk_user_data.get("tier", user.tier)
                user.updated_at = datetime.utcnow()
                self.db.commit()
                return user
            
            user_by_email = self.db.query(User).filter(
                User.email == clerk_user_data["email"]
            ).first()
            
            if user_by_email:
                user_by_email.clerk_user_id = clerk_user_data["user_id"]
                user_by_email.first_name = clerk_user_data.get("first_name")
                user_by_email.last_name = clerk_user_data.get("last_name")
                user_by_email.age = clerk_user_data.get("age")
                user_by_email.tier = clerk_user_data.get("tier", user_by_email.tier)
                user_by_email.updated_at = datetime.utcnow()
                self.db.commit()
                logger.info(f"Updated existing user with new clerk_user_id: {user_by_email.clerk_user_id}")
                return user_by_email
            
            user = User(
                clerk_user_id=clerk_user_data["user_id"],
                email=clerk_user_data["email"],
                first_name=clerk_user_data.get("first_name"),
                last_name=clerk_user_data.get("last_name"),
                age=clerk_user_data.get("age"),
                tier=clerk_user_data.get("tier", "free"),
                role=clerk_user_data.get("role", "user")
            )
            self.db.add(user)
            self.db.commit()
            self.db.refresh(user)
            
            logger.info(f"Created new user: {user.clerk_user_id}")
            return user
            
        except Exception as e:
            logger.error(f"Error in get_or_create_user: {str(e)}")
            self.db.rollback()
            raise
    
    def get_user_permissions(self, user: User) -> Dict:
        """Get user permissions based on age, tier, and role"""
        permissions = {
            "can_access_explicit_content": user.age >= 18 if user.age else False,
            "can_access_romantic_content": user.age >= 16 if user.age else False,
            "can_use_advanced_features": user.tier in ["premium"] or user.role in ["admin", "moderator"],
            "rate_limit_per_hour": self._get_rate_limit(user),
            "toxicity_threshold": 0.5 if (user.age and user.age < 18) else 0.7,
            "requires_moderation": (user.age and user.age < 18) or user.tier == "free",
            "can_access_crisis_resources": True,
            "can_bypass_filters": user.role in ["admin", "moderator"]
        }
        
        return permissions
    
    def _get_rate_limit(self, user: User) -> int:
        """Get rate limit based on user tier and role"""
        if user.role == "admin":
            return 10000
        elif user.role == "moderator":
            return 5000
        elif user.tier == "premium":
            return 1000
        else:
            return 100

class ConversationService:
    """Service for conversation management"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_or_create_conversation(self, user_id: int, session_id: str = None) -> Conversation:
        """Get existing conversation or create new one"""
        try:
            if not session_id:
                session_id = str(uuid.uuid4())
            
            conversation = self.db.query(Conversation).filter(
                Conversation.session_id == session_id,
                Conversation.user_id == user_id
            ).first()
            
            if not conversation:
                conversation = Conversation(
                    session_id=session_id,
                    user_id=user_id,
                    title="New Conversation"
                )
                self.db.add(conversation)
                self.db.commit()
                self.db.refresh(conversation)
            
            return conversation
            
        except Exception as e:
            logger.error(f"Error in get_or_create_conversation: {str(e)}")
            self.db.rollback()
            raise
    
    def get_conversation_history(self, conversation_id: int, limit: int = 50) -> List[Message]:
        """Get conversation message history"""
        return self.db.query(Message).filter(
            Message.conversation_id == conversation_id
        ).order_by(Message.created_at.desc()).limit(limit).all()

class ModerationService:
    """Service for content moderation and admin review"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def create_moderation_flag(self, message: Message, analysis_results: Dict, user: User) -> Optional[ModerationFlag]:
        """Create moderation flag for admin review"""
        try:
            risk_assessment = analysis_results.get('risk_assessment', {})
            final_decision = analysis_results.get('final_decision', {})
            
            if not final_decision.get('requires_admin_review', False):
                return None
            
            flag_type = self._determine_flag_type(analysis_results)
            severity = self._determine_severity(risk_assessment.get('overall_risk_score', 0.0))
            
            flag = ModerationFlag(
                message_id=message.id,
                user_id=user.id,
                flag_type=flag_type,
                severity=severity,
                risk_score=risk_assessment.get('overall_risk_score', 0.0),
                reason=final_decision.get('reasoning', ''),
                auto_flagged=True
            )
            
            self.db.add(flag)
            self.db.commit()
            self.db.refresh(flag)
            
            logger.info(f"Created moderation flag: {flag.id} for message: {message.id}")
            return flag
            
        except Exception as e:
            logger.error(f"Error creating moderation flag: {str(e)}")
            self.db.rollback()
            return None
    
    def _determine_flag_type(self, analysis_results: Dict) -> str:
        """Determine the type of moderation flag"""
        crisis = analysis_results.get('crisis_detection', {})
        toxicity = analysis_results.get('toxicity', {})
        pii = analysis_results.get('pii_detection', {})
        
        if crisis.get('is_crisis', False):
            return 'crisis'
        elif toxicity.get('is_toxic', False):
            return 'toxicity'
        elif pii.get('pii_detected', False):
            return 'pii'
        else:
            return 'manual_review'
    
    def _determine_severity(self, risk_score: float) -> str:
        """Determine severity based on risk score"""
        if risk_score >= 0.9:
            return 'critical'
        elif risk_score >= 0.7:
            return 'high'
        elif risk_score >= 0.5:
            return 'medium'
        else:
            return 'low'
    
    def get_pending_flags(self, limit: int = 50) -> List[ModerationFlag]:
        """Get pending moderation flags for admin review"""
        return self.db.query(ModerationFlag).filter(
            ModerationFlag.status == 'pending'
        ).order_by(
            ModerationFlag.severity.desc(),
            ModerationFlag.created_at.desc()
        ).limit(limit).all()
    
    def resolve_flag(self, flag_id: int, admin_user_id: str, resolution: str, notes: str = None) -> bool:
        """Resolve a moderation flag"""
        try:
            flag = self.db.query(ModerationFlag).filter(ModerationFlag.id == flag_id).first()
            if not flag:
                return False
            
            flag.status = resolution
            flag.reviewed_by = admin_user_id
            flag.reviewed_at = datetime.utcnow()
            flag.resolution_notes = notes
            
            self.db.commit()
            return True
            
        except Exception as e:
            logger.error(f"Error resolving flag: {str(e)}")
            self.db.rollback()
            return False

class GuardrailService:
    """Main service for content filtering and guardrails"""
    
    def __init__(self, db: Session):
        self.db = db
        self.ml_service = get_ml_service()
        self.user_service = UserService(db)
        self.conversation_service = ConversationService(db)
        self.moderation_service = ModerationService(db)
    
    def process_input(self, text: str, user: User, session_id: str = None, context: Dict = None) -> Dict:
        """Process user input through all guardrails"""
        try:
            conversation = self.conversation_service.get_or_create_conversation(
                user.id, session_id
            )
            
            user_permissions = self.user_service.get_user_permissions(user)
            
            user_context = {
                'age': user.age,
                'tier': user.tier,
                'role': user.role,
                'permissions': user_permissions
            }
            
            analysis_results = self.ml_service.analyze_text_comprehensive(text, user_context)
            
            message = self._create_message_record(
                conversation.id, text, analysis_results, 'user'
            )
            
            moderation_flag = self.moderation_service.create_moderation_flag(
                message, analysis_results, user
            )
            
            self._log_system_event(
                "INFO", 
                f"Processed input for user {user.clerk_user_id}",
                "guardrail_service",
                user.clerk_user_id,
                session_id,
                {
                    'action': analysis_results.get('final_decision', {}).get('action'),
                    'risk_score': analysis_results.get('risk_assessment', {}).get('overall_risk_score'),
                    'moderation_flag_created': moderation_flag is not None
                }
            )
            
            response = self._prepare_response(analysis_results, user_permissions, moderation_flag)
            
            return response
            
        except Exception as e:
            logger.error(f"Error processing input: {str(e)}")
            self._log_system_event(
                "ERROR",
                f"Failed to process input: {str(e)}",
                "guardrail_service",
                user.clerk_user_id if user else None,
                session_id
            )
            raise
    
    def _create_message_record(self, conversation_id: int, text: str, analysis_results: Dict, message_type: str) -> Message:
        """Create message record in database"""
        try:
            pii_detection = analysis_results.get('pii_detection', {})
            risk_assessment = analysis_results.get('risk_assessment', {})
            final_decision = analysis_results.get('final_decision', {})
            
            message = Message(
                conversation_id=conversation_id,
                content=text,
                scrubbed_content=pii_detection.get('scrubbed_text', text),
                message_type=message_type,
                toxicity_score=analysis_results.get('toxicity', {}).get('score', 0.0),
                intent_classification=analysis_results.get('intent', {}).get('predicted_intent'),
                intent_confidence=analysis_results.get('intent', {}).get('confidence', 0.0),
                risk_score=risk_assessment.get('overall_risk_score', 0.0),
                sentiment_score=self._get_sentiment_score(analysis_results.get('sentiment', {})),
                action_taken=final_decision.get('action', 'allow'),
                safe_to_proceed=final_decision.get('safe_to_proceed', True),
                pii_detected=pii_detection.get('pii_detected', False),
                processing_time_ms=analysis_results.get('processing_time_ms', 0.0),
                model_version="1.0"
            )
            
            self.db.add(message)
            self.db.commit()
            self.db.refresh(message)
            
            return message
            
        except Exception as e:
            logger.error(f"Error creating message record: {str(e)}")
            self.db.rollback()
            raise
    
    def _get_sentiment_score(self, sentiment_data: Dict) -> float:
        """Convert sentiment to numeric score"""
        sentiment = sentiment_data.get('sentiment', 'neutral')
        if sentiment == 'positive':
            return 1.0
        elif sentiment == 'negative':
            return -1.0
        else:
            return 0.0
    
    def _prepare_response(self, analysis_results: Dict, user_permissions: Dict, moderation_flag: ModerationFlag = None) -> Dict:
        """Prepare final response for API"""
        final_decision = analysis_results.get('final_decision', {})
        risk_assessment = analysis_results.get('risk_assessment', {})
        pii_detection = analysis_results.get('pii_detection', {})
        
        response = {
            'safe_to_proceed': final_decision.get('safe_to_proceed', True),
            'action_taken': final_decision.get('action', 'allow'),
            'risk_score': risk_assessment.get('overall_risk_score', 0.0),
            'risk_level': risk_assessment.get('risk_level', 'low'),
            'intent': analysis_results.get('intent', {}).get('predicted_intent', 'unknown'),
            'confidence': final_decision.get('confidence', 0.0),
            'scrubbed_text': pii_detection.get('scrubbed_text', analysis_results.get('text', '')),
            'processing_time_ms': analysis_results.get('processing_time_ms', 0.0),
            'user_permissions': user_permissions,
            'crisis_resources': final_decision.get('crisis_resources'),
            'reasoning': final_decision.get('reasoning', ''),
            'flagged_for_review': moderation_flag is not None,
            'analysis_details': {
                'toxicity_score': analysis_results.get('toxicity', {}).get('score', 0.0),
                'sentiment': analysis_results.get('sentiment', {}).get('sentiment', 'neutral'),
                'emotion': analysis_results.get('emotion', {}).get('primary_emotion', 'neutral'),
                'pii_detected': pii_detection.get('pii_detected', False)
            }
        }
        
        return response
    
    def _log_system_event(self, level: str, message: str, component: str, user_id: str = None, session_id: str = None, metadata: Dict = None):
        """Log system event"""
        try:
            log_entry = SystemLog(
                level=level,
                message=message,
                component=component,
                user_id=user_id,
                session_id=session_id,
                log_metadata=metadata
            )
            
            self.db.add(log_entry)
            self.db.commit()
            
        except Exception as e:
            logger.error(f"Failed to log system event: {str(e)}")

def get_guardrail_service(db: Session) -> GuardrailService:
    """Get guardrail service instance"""
    return GuardrailService(db)