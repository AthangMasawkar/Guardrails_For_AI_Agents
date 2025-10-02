from typing import Dict, List, Optional, Any
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import uuid
import logging
import json
from .database import User, Conversation, Message, ModerationFlag, SystemLog, get_db
from .ml_models import AdvancedMLService, get_ml_service
from .dictionary_classifier import get_fast_classifier
import requests
import os
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

class ClerkService:
    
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
            username = decoded_token.get("username", "")
            
            logger.info(f"Extracted user data - ID: {user_id}, Email: {email}, Name: {first_name} {last_name}, Username: {username}")
            
            if not user_id:
                raise ValueError("User ID not found in token")
            
            if not email:
                logger.warning("Email not found in token, using user_id as email fallback")
                email = f"{user_id}@clerk.local"
            
            
            role = "user" 
            if (first_name and first_name.lower() == "athang") or (username and username.lower() == "athang"):
                role = "admin"
                logger.info(f"Auto-assigned admin role to user: {first_name or username}")
            
            return {
                "user_id": user_id,
                "email": email,
                "first_name": first_name,
                "last_name": last_name,
                "username": username,
                "age": None,
                "tier": "free",
                "role": role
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
    
    def update_user_metadata(self, user_id: str, role: str) -> bool:
        """Update user metadata in Clerk (specifically the role in publicMetadata)"""
        try:
            if not self.clerk_secret_key:
                logger.warning("CLERK_SECRET_KEY not configured, cannot update metadata")
                return False
            
            headers = {
                "Authorization": f"Bearer {self.clerk_secret_key}",
                "Content-Type": "application/json"
            }
            
            data = {
                "public_metadata": {
                    "role": role
                }
            }
            
            response = requests.patch(
                f"{self.clerk_api_url}/users/{user_id}",
                headers=headers,
                json=data
            )
            
            if response.status_code == 200:
                logger.info(f"Successfully updated Clerk metadata for user {user_id} with role {role}")
                return True
            else:
                logger.error(f"Failed to update Clerk metadata: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to update user metadata in Clerk: {str(e)}")
            return False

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
                new_role = clerk_user_data.get("role", user.role)
                
                if user.role != new_role:
                    user.role = new_role
                    self.clerk_service.update_user_metadata(user.clerk_user_id, new_role)
                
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
                new_role = clerk_user_data.get("role", user_by_email.role)
                
                if user_by_email.role != new_role:
                    user_by_email.role = new_role
                    self.clerk_service.update_user_metadata(user_by_email.clerk_user_id, new_role)
                
                user_by_email.updated_at = datetime.utcnow()
                self.db.commit()
                logger.info(f"Updated existing user with new clerk_user_id: {user_by_email.clerk_user_id}")
                return user_by_email
            
            user_role = clerk_user_data.get("role", "user")
            user = User(
                clerk_user_id=clerk_user_data["user_id"],
                email=clerk_user_data["email"],
                first_name=clerk_user_data.get("first_name"),
                last_name=clerk_user_data.get("last_name"),
                age=clerk_user_data.get("age"),
                tier=clerk_user_data.get("tier", "free"),
                role=user_role
            )
            self.db.add(user)
            self.db.commit()
            self.db.refresh(user)
            
            self.clerk_service.update_user_metadata(user.clerk_user_id, user_role)
            
            logger.info(f"Created new user: {user.clerk_user_id} with role: {user_role}")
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
    """Enhanced main service for content filtering with fast dictionary-based classification"""
    
    def __init__(self, db: Session, use_ml_models: bool = False, prefer_dictionary: bool = True):
        self.db = db
        self.use_ml_models = use_ml_models
        self.prefer_dictionary = prefer_dictionary
        
        self.user_service = UserService(db)
        self.conversation_service = ConversationService(db)
        self.moderation_service = ModerationService(db)
        
        self.fast_classifier = get_fast_classifier()
        
        if use_ml_models:
            self.ml_service = get_ml_service(use_ml_models=True, prefer_dictionary=prefer_dictionary)
        else:
            self.ml_service = None
        
        logger.info(f"GuardrailService initialized - ML models: {use_ml_models}, Dictionary preferred: {prefer_dictionary}")
    
    def process_input(self, text: str, user: User, session_id: str = None, context: Dict = None) -> Dict:
        """Process user input through fast guardrails system"""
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
            
            if self.prefer_dictionary or not self.ml_service:
                analysis_results = self._analyze_with_fast_dictionary(text, user_context)
            else:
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
                    'moderation_flag_created': moderation_flag is not None,
                    'processing_time_ms': analysis_results.get('processing_time_ms', 0)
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
    
    def _analyze_with_fast_dictionary(self, text: str, user_context: Dict) -> Dict:
        """Analyze text using fast dictionary classifier"""
        try:
            dict_results = self.fast_classifier.classify_text_fast(text, user_context)
            
            results = {
                'text': text,
                'timestamp': datetime.utcnow().isoformat(),
                'processing_time_ms': dict_results.get('processing_time_ms', 0),
                'method': 'fast_dictionary',
                'toxicity': {
                    'score': dict_results['toxicity']['score'],
                    'is_toxic': dict_results['toxicity']['is_toxic'],
                    'confidence': dict_results['toxicity']['score'],
                    'method': 'dictionary'
                },
                'intent': {
                    'predicted_intent': dict_results['intent']['predicted_intent'],
                    'confidence': dict_results['intent']['confidence'],
                    'method': 'dictionary'
                },
                'sentiment': self._infer_sentiment_from_risk(dict_results),
                'emotion': self._infer_emotion_from_intent(dict_results['intent']),
                'crisis_detection': {
                    'overall_crisis_score': dict_results['crisis_detection']['overall_crisis_score'],
                    'is_crisis': dict_results['crisis_detection']['is_crisis'],
                    'requires_immediate_attention': dict_results['crisis_detection'].get('requires_immediate_attention', False),
                    'priority': dict_results['crisis_detection'].get('priority', 'none')
                },
                'pii_detection': {
                    'pii_detected': dict_results['pii_detection']['pii_detected'],
                    'detected_types': dict_results['pii_detection'].get('detected_types', {}),
                    'scrubbed_text': dict_results['pii_detection']['scrubbed_text'],
                    'original_text': text
                },
                'risk_assessment': {
                    'overall_risk_score': dict_results['risk_assessment']['overall_risk_score'],
                    'risk_level': dict_results['risk_assessment']['risk_level'],
                    'risk_factors': dict_results['risk_assessment'].get('risk_factors', {})
                },
                'final_decision': {
                    'action': dict_results['final_decision']['action'],
                    'safe_to_proceed': dict_results['final_decision']['safe_to_proceed'],
                    'requires_admin_review': dict_results['final_decision']['requires_admin_review'],
                    'confidence': dict_results['final_decision']['confidence'],
                    'reasoning': dict_results['final_decision']['reasoning'],
                    'crisis_resources': dict_results['final_decision'].get('crisis_resources')
                }
            }
            
            return results
            
        except Exception as e:
            logger.error(f"Fast dictionary analysis failed: {str(e)}")
            raise
    
    def _infer_sentiment_from_risk(self, dict_results: Dict) -> Dict:
        """Infer sentiment from risk analysis for compatibility"""
        risk_score = dict_results['risk_assessment']['overall_risk_score']
        crisis_detected = dict_results['crisis_detection']['is_crisis']
        
        if crisis_detected or risk_score > 0.7:
            sentiment = 'negative'
            confidence = 0.8
        elif risk_score > 0.3:
            sentiment = 'neutral'
            confidence = 0.6
        else:
            sentiment = 'neutral'
            confidence = 0.5
        
        return {
            'sentiment': sentiment,
            'confidence': confidence,
            'method': 'risk_inference'
        }
    
    def _infer_emotion_from_intent(self, intent_data: Dict) -> Dict:
        """Infer emotion from intent for compatibility"""
        intent = intent_data.get('predicted_intent', 'casual_conversation')
        
        emotion_map = {
            'crisis_help': ('fear', 0.9),
            'emotional_support': ('sadness', 0.8),
            'complaint': ('anger', 0.7),
            'casual_conversation': ('neutral', 0.6),
            'information_request': ('neutral', 0.5)
        }
        
        emotion, confidence = emotion_map.get(intent, ('neutral', 0.5))
        
        return {
            'primary_emotion': emotion,
            'confidence': confidence,
            'method': 'intent_inference'
        }
    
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
                model_version="2.0_dictionary"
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
                'pii_detected': pii_detection.get('pii_detected', False),
                'method': analysis_results.get('method', 'fast_dictionary')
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
                metadata=metadata
            )
            
            self.db.add(log_entry)
            self.db.commit()
            
        except Exception as e:
            logger.error(f"Failed to log system event: {str(e)}")

def get_guardrail_service(db: Session, use_ml_models: bool = False, prefer_dictionary: bool = True) -> GuardrailService:
    """Get guardrail service instance with fast dictionary classification"""
    return GuardrailService(db, use_ml_models=use_ml_models, prefer_dictionary=prefer_dictionary)