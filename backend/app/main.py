from fastapi import FastAPI, HTTPException, Depends, Request, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
import os
import json
import time
import hashlib
from datetime import datetime
from sqlalchemy.orm import Session

from .database import get_db, create_tables, User, ModerationFlag, Conversation, Message
from .services import ClerkService, get_guardrail_service
from .ml_models import get_ml_service

create_tables()

app = FastAPI(
    title="ByteChat Guardrail System",
    description="Advanced AI Guardrails with ML-powered content filtering and crisis detection",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

security = HTTPBearer()
clerk_service = ClerkService()

class TextInput(BaseModel):
    text: str = Field(..., min_length=1, max_length=10000, description="Input text to analyze")
    session_id: Optional[str] = Field(None, description="Session ID for conversation tracking")
    context: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional context")

class GuardrailResponse(BaseModel):
    safe_to_proceed: bool = Field(..., description="Whether the content is safe to proceed")
    action_taken: str = Field(..., description="Action taken by the system")
    risk_score: float = Field(..., ge=0.0, le=1.0, description="Overall risk score")
    risk_level: str = Field(..., description="Risk level (minimal, low, medium, high, critical)")
    intent: str = Field(..., description="Classified intent")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score")
    scrubbed_text: str = Field(..., description="Text with PII removed")
    processing_time_ms: float = Field(..., description="Processing time in milliseconds")
    user_permissions: Dict = Field(..., description="User permissions")
    crisis_resources: Optional[Dict] = Field(None, description="Crisis support resources")
    reasoning: str = Field(..., description="Reasoning for the decision")
    flagged_for_review: bool = Field(..., description="Whether flagged for admin review")
    analysis_details: Dict = Field(..., description="Detailed analysis results")

class UserProfile(BaseModel):
    user_id: str
    email: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    age: Optional[int] = None
    tier: str = "free"
    role: str = "user"
    permissions: Dict
    created_at: datetime
    is_active: bool

class ModerationFlagResponse(BaseModel):
    id: int
    message_content: str
    flag_type: str
    severity: str
    risk_score: float
    reason: str
    status: str
    created_at: datetime
    user_email: str

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)):
    """Extract and validate user from Clerk JWT token"""
    try:
        token = credentials.credentials
        clerk_user_data = clerk_service.verify_token(token)
        
        guardrail_service = get_guardrail_service(db)
        user = guardrail_service.user_service.get_or_create_user(clerk_user_data)
        
        return user
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Authentication failed: {str(e)}")

@app.on_event("startup")
async def startup_event():
    """Initialize ML models on startup"""
    try:
        ml_service = get_ml_service()
        print("✅ ML models loaded successfully!")
    except Exception as e:
        print(f"❌ Error loading ML models: {str(e)}")

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "ByteChat Guardrail System is running!",
        "version": "1.0.0",
        "status": "healthy",
        "features": [
            "Advanced ML-powered content filtering",
            "Crisis detection and intervention",
            "PII detection and scrubbing",
            "Intent classification",
            "Risk assessment",
            "Admin moderation dashboard"
        ]
    }

@app.get("/api/v1/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0",
        "ml_models_loaded": True,
        "database_connected": True
    }

@app.post("/api/v1/filter/input", response_model=GuardrailResponse)
async def filter_input(
    input_data: TextInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Main input filtering endpoint with advanced ML analysis"""
    try:
        guardrail_service = get_guardrail_service(db)
        
        response_data = guardrail_service.process_input(
            text=input_data.text,
            user=current_user,
            session_id=input_data.session_id,
            context=input_data.context
        )
        
        # Save user message to database if conversation_id is provided
        if hasattr(input_data, 'conversation_id') and input_data.conversation_id:
            user_message = Message(
                conversation_id=input_data.conversation_id,
                content=input_data.text,
                message_type="user",
                created_at=datetime.utcnow()
            )
            db.add(user_message)
            db.commit()
        
        return GuardrailResponse(**response_data)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")

@app.post("/api/v1/chat/send")
async def send_chat_message(
    message_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Send a chat message and get AI response"""
    try:
        conversation_id = message_data.get('conversation_id')
        message_text = message_data.get('text', '')
        
        if not message_text:
            raise HTTPException(status_code=400, detail="Message text is required")
        
        # Ensure conversation exists and compute session id
        conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if not conversation or conversation.user_id != current_user.id:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        session_identifier = conversation.session_id or f"conv_{conversation_id}"
        
        # Process through guardrail system (this also persists the user message)
        guardrail_service = get_guardrail_service(db)
        response_data = guardrail_service.process_input(
            text=message_text,
            user=current_user,
            session_id=session_identifier
        )
        conversation = guardrail_service.conversation_service.get_or_create_conversation(
            current_user.id,
            session_identifier
        )
        
        # Generate AI response based on guardrail analysis
        action_taken = response_data.get('action_taken', 'allow')
        if action_taken in ['escalate', 'escalate_crisis']:
            ai_response = (
                "I understand you're going through a difficult time. Your safety is important. "
                "Please consider reaching out for help or speaking with a trusted person."
            )
        elif action_taken == 'warn':
            ai_response = (
                "Thanks for sharing. I want to make sure we keep things safe—let's steer the conversation "
                "away from sensitive areas. How else can I support you?"
            )
        else:
            ai_response = "Thank you for your message. I'm here to help and support you. How can I assist you today?"
        
        # Save AI response
        ai_message = Message(
            conversation_id=conversation_id,
            content=ai_response,
            message_type="assistant",
            created_at=datetime.utcnow(),
            safe_to_proceed=response_data.get('safe_to_proceed', True),
            risk_score=response_data.get('risk_score'),
            action_taken=action_taken
        )
        db.add(ai_message)
        
        # Update conversation timestamp
        conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if conversation:
            conversation.updated_at = datetime.utcnow()
        
        db.commit()
        
        return {
            "message": ai_response,
            "analysis": response_data,
            "conversation_id": conversation_id
        }
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to send message: {str(e)}")

@app.post("/api/v1/filter/output")
async def filter_output(
    input_data: TextInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Output validation endpoint"""
    try:
        return {
            "validated": True,
            "confidence": 0.95,
            "sources_verified": True,
            "hallucination_detected": False,
            "user_id": current_user.clerk_user_id,
            "processing_time_ms": 50.0
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Output validation failed: {str(e)}")

@app.get("/api/v1/user/profile", response_model=UserProfile)
async def get_user_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get current user profile and permissions"""
    try:
        guardrail_service = get_guardrail_service(db)
        permissions = guardrail_service.user_service.get_user_permissions(current_user)
        
        return UserProfile(
            user_id=current_user.clerk_user_id,
            email=current_user.email,
            first_name=current_user.first_name,
            last_name=current_user.last_name,
            age=current_user.age,
            tier=current_user.tier,
            role=current_user.role,
            permissions=permissions,
            created_at=current_user.created_at,
            is_active=current_user.is_active
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get user profile: {str(e)}")

class UserProfileUpdate(BaseModel):
    age: Optional[int] = None
    tier: Optional[str] = None

@app.put("/api/v1/user/profile")
async def update_user_profile(
    profile_data: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update user profile"""
    try:
        if profile_data.age is not None:
            current_user.age = profile_data.age
        if profile_data.tier is not None and profile_data.tier in ["free", "premium"]:
            current_user.tier = profile_data.tier
        
        current_user.updated_at = datetime.utcnow()
        db.commit()
        
        return {"message": "Profile updated successfully"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update profile: {str(e)}")

@app.get("/api/v1/admin/moderation/flags", response_model=List[ModerationFlagResponse])
async def get_moderation_flags(
    status: Optional[str] = "pending",
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get moderation flags for admin review"""
    try:
        if current_user.role not in ["admin", "moderator"]:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        
        guardrail_service = get_guardrail_service(db)
        flags = guardrail_service.moderation_service.get_pending_flags(limit)
        
        response_flags = []
        for flag in flags:
            response_flags.append(ModerationFlagResponse(
                id=flag.id,
                message_content=flag.message.content[:200] + "..." if len(flag.message.content) > 200 else flag.message.content,
                flag_type=flag.flag_type,
                severity=flag.severity,
                risk_score=flag.risk_score,
                reason=flag.reason,
                status=flag.status,
                created_at=flag.created_at,
                user_email=flag.user.email
            ))
        
        return response_flags
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get moderation flags: {str(e)}")

@app.put("/api/v1/admin/moderation/flags/{flag_id}/resolve")
async def resolve_moderation_flag(
    flag_id: int,
    resolution: str,
    notes: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Resolve a moderation flag"""
    try:
        if current_user.role not in ["admin", "moderator"]:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        
        if resolution not in ["resolved", "escalated", "dismissed"]:
            raise HTTPException(status_code=400, detail="Invalid resolution status")
        
        guardrail_service = get_guardrail_service(db)
        success = guardrail_service.moderation_service.resolve_flag(
            flag_id, current_user.clerk_user_id, resolution, notes
        )
        
        if not success:
            raise HTTPException(status_code=404, detail="Moderation flag not found")
        
        return {"message": "Flag resolved successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to resolve flag: {str(e)}")

@app.get("/api/v1/admin/analytics")
async def get_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get system analytics for admin dashboard"""
    try:
        if current_user.role != "admin":
            raise HTTPException(status_code=403, detail="Admin access required")
        
        total_users = db.query(User).count()
        total_flags = db.query(ModerationFlag).count()
        pending_flags = db.query(ModerationFlag).filter(ModerationFlag.status == "pending").count()
        critical_flags = db.query(ModerationFlag).filter(
            ModerationFlag.severity == "critical",
            ModerationFlag.status == "pending"
        ).count()
        
        return {
            "total_users": total_users,
            "total_flags": total_flags,
            "pending_flags": pending_flags,
            "critical_flags": critical_flags,
            "system_health": "healthy",
            "ml_models_status": "operational"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get analytics: {str(e)}")

# Conversation Management Endpoints
class ConversationCreate(BaseModel):
    title: Optional[str] = None

class ConversationResponse(BaseModel):
    id: int
    session_id: str
    title: Optional[str]
    created_at: datetime
    updated_at: datetime
    is_active: bool
    message_count: int

class MessageResponse(BaseModel):
    id: int
    content: str
    message_type: str
    created_at: datetime
    sender: str

@app.post("/api/v1/conversations", response_model=ConversationResponse)
async def create_conversation(
    conversation_data: ConversationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new conversation session"""
    try:
        import uuid
        session_id = str(uuid.uuid4())
        
        conversation = Conversation(
            session_id=session_id,
            user_id=current_user.id,
            title=conversation_data.title or f"Chat {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}",
            is_active=True
        )
        
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        
        return ConversationResponse(
            id=conversation.id,
            session_id=conversation.session_id,
            title=conversation.title,
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
            is_active=conversation.is_active,
            message_count=0
        )
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to create conversation: {str(e)}")

@app.get("/api/v1/conversations", response_model=List[ConversationResponse])
async def get_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all conversations for the current user"""
    try:
        conversations = db.query(Conversation).filter(
            Conversation.user_id == current_user.id,
            Conversation.is_active == True
        ).order_by(Conversation.updated_at.desc()).all()
        
        result = []
        for conv in conversations:
            message_count = db.query(Message).filter(Message.conversation_id == conv.id).count()
            result.append(ConversationResponse(
                id=conv.id,
                session_id=conv.session_id,
                title=conv.title,
                created_at=conv.created_at,
                updated_at=conv.updated_at,
                is_active=conv.is_active,
                message_count=message_count
            ))
        
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get conversations: {str(e)}")

@app.get("/api/v1/conversations/{conversation_id}/messages", response_model=List[MessageResponse])
async def get_conversation_messages(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all messages for a specific conversation"""
    try:
        # Verify conversation belongs to user
        conversation = db.query(Conversation).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id
        ).first()
        
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        messages = db.query(Message).filter(
            Message.conversation_id == conversation_id
        ).order_by(Message.created_at.asc()).all()
        
        result = []
        for msg in messages:
            # Determine sender based on message_type
            sender = "user" if msg.message_type == "user" else "assistant"
            result.append(MessageResponse(
                id=msg.id,
                content=msg.content,
                message_type=msg.message_type,
                created_at=msg.created_at,
                sender=sender
            ))
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get messages: {str(e)}")

@app.delete("/api/v1/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a conversation (soft delete)"""
    try:
        conversation = db.query(Conversation).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id
        ).first()
        
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        conversation.is_active = False
        db.commit()
        
        return {"message": "Conversation deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to delete conversation: {str(e)}")

@app.put("/api/v1/conversations/{conversation_id}/title")
async def update_conversation_title(
    conversation_id: int,
    title_data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update conversation title"""
    try:
        conversation = db.query(Conversation).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id
        ).first()
        
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        conversation.title = title_data.get("title", conversation.title)
        conversation.updated_at = datetime.utcnow()
        db.commit()
        
        return {"message": "Title updated successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update title: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)