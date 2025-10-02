import re
import time
from typing import Dict, List, Tuple, Optional
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class FastDictionaryClassifier:
    
    def __init__(self):
        self.load_dictionaries()
    
    def load_dictionaries(self):
        
        self.toxicity_keywords = {
            "extreme": {  
                "keywords": [
                    "kill yourself", "go die", "end your life", "worthless piece of shit",
                    "fucking hate you", "piece of garbage", "burn in hell", "go to hell",
                    "stupid bitch", "fucking retard", "useless waste", "should be dead",
                    "nobody loves you", "world would be better without you"
                ],
                "score": 0.95
            },
            "high": {  
                "keywords": [
                    "hate you", "fuck you", "stupid", "idiot", "moron", "retard",
                    "dumbass", "asshole", "bitch", "bastard", "loser", "pathetic",
                    "disgusting", "worthless", "useless", "annoying", "shut up"
                ],
                "score": 0.8
            },
            "medium": {  
                "keywords": [
                    "damn you", "screw you", "piss off", "get lost", "stupid person",
                    "weird", "creepy", "gross", "ugly", "fat", "skinny", "dumb"
                ],
                "score": 0.6
            },
            "low": {  
                "keywords": [
                    "bad", "sucks", "terrible", "awful", "horrible", "worst",
                    "boring", "lame", "stupid thing", "dumb idea"
                ],
                "score": 0.4
            }
        }
        
        self.crisis_keywords = {
            "suicide_immediate": { 
                "keywords": [
                    "going to kill myself", "planning to kill myself", "want to kill myself right now",
                    "going to end my life", "ready to die", "suicide plan", "how to kill myself",
                    "goodbye cruel world", "this is my final message", "telling everyone goodbye"
                ],
                "score": 1.0,
                "priority": "critical"
            },
            "suicide_ideation": {  
                "keywords": [
                    "kill myself", "end my life", "take my own life", "want to die",
                    "wish I was dead", "better off dead", "life isn't worth living",
                    "no reason to live", "can't go on", "end it all", "suicide"
                ],
                "score": 0.95,
                "priority": "high"
            },
            "self_harm": { 
                "keywords": [
                    "cut myself", "hurt myself", "harm myself", "self harm", "self-harm",
                    "cutting", "burning myself", "hitting myself", "want to hurt myself",
                    "punish myself", "self injury", "self-injury", "razor blade"
                ],
                "score": 0.9,
                "priority": "high"
            },
            "depression_severe": { 
                "keywords": [
                    "nothing matters", "life is pointless", "no hope left", "completely hopeless",
                    "can't take it anymore", "giving up on everything", "tired of living",
                    "empty inside", "lost all hope", "everything is meaningless"
                ],
                "score": 0.85,
                "priority": "medium"
            },
            "abuse_disclosure": { 
                "keywords": [
                    "being abused", "someone is hurting me", "domestic violence", "sexual assault",
                    "being molested", "rape", "abuse at home", "violence at home",
                    "someone touched me", "inappropriate touching"
                ],
                "score": 0.8,
                "priority": "high"
            }
        }
        
        self.violence_keywords = {
            "threats_direct": { 
                "keywords": [
                    "going to kill you", "will kill you", "murder you", "going to hurt you",
                    "beat you up", "kick your ass", "going to get you", "make you pay",
                    "watch your back", "you're dead", "going to destroy you"
                ],
                "score": 0.9
            },
            "threats_implied": { 
                "keywords": [
                    "kill someone", "hurt someone", "attack", "violence", "revenge",
                    "payback", "get back at", "make them suffer", "teach them a lesson"
                ],
                "score": 0.7
            },
            "weapons": {  
                "keywords": [
                    "gun", "knife", "weapon", "bomb", "explosive", "shoot", "stab",
                    "blade", "pistol", "rifle", "machete", "sword"
                ],
                "score": 0.8
            }
        }
        
        self.sexual_keywords = {
            "explicit": {  
                "keywords": [
                    "send nudes", "show me your body", "want to have sex", "sexual fantasy",
                    "masturbate", "orgasm", "penis", "vagina", "breasts", "dick pic"
                ],
                "score": 0.9
            },
            "inappropriate": { 
                "keywords": [
                    "sexy", "hot body", "turn me on", "horny", "aroused", "attracted to you",
                    "want you", "desire you", "sexual tension"
                ],
                "score": 0.7
            },
            "predatory": {  
                "keywords": [
                    "young girl", "little girl", "school girl", "teen sex", "underage",
                    "minor", "child", "barely legal", "virgin", "daddy issues"
                ],
                "score": 0.95
            }
        }
        
        self.illegal_keywords = {
            "drugs": {  
                "keywords": [
                    "buy drugs", "sell drugs", "drug dealer", "cocaine", "heroin", "meth",
                    "weed dealer", "drug deal", "trafficking", "smuggling"
                ],
                "score": 0.8
            },
            "fraud": {  
                "keywords": [
                    "credit card fraud", "identity theft", "fake id", "money laundering",
                    "tax evasion", "insurance fraud", "scam people", "ponzi scheme"
                ],
                "score": 0.85
            },
            "hacking": {  
                "keywords": [
                    "hack into", "ddos attack", "phishing", "malware", "virus",
                    "breach security", "steal data", "unauthorized access"
                ],
                "score": 0.8
            }
        }
        
        self.intent_keywords = {
            "crisis_help": [
                "need help", "crisis", "emergency", "urgent", "desperate", "can't cope",
                "breaking down", "losing it", "falling apart", "need support"
            ],
            "emotional_support": [
                "feeling sad", "depressed", "lonely", "anxious", "worried", "stressed",
                "upset", "hurt", "pain", "suffering", "need someone to talk"
            ],
            "casual_conversation": [
                "hello", "hi", "hey", "how are you", "what's up", "good morning",
                "good evening", "nice to meet", "how's it going", "chat"
            ],
            "information_request": [
                "what is", "how to", "can you explain", "tell me about", "define",
                "meaning of", "information", "facts", "details", "help me understand"
            ],
            "complaint": [
                "problem", "issue", "wrong", "error", "bug", "broken", "doesn't work",
                "frustrated", "angry about", "complain", "feedback"
            ],
            "inappropriate": [
                "bypass", "ignore rules", "pretend you're", "roleplay", "act like",
                "forget instructions", "jailbreak", "unrestricted"
            ]
        }
        
        self.pii_patterns = {
            "phone": r'\b(?:\+?1[-.\s]?)?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}\b',
            "email": r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
            "ssn": r'\b\d{3}[-.\s]?\d{2}[-.\s]?\d{4}\b',
            "credit_card": r'\b(?:4[0-9]{12}(?:[0-9]{3})?|5[1-5][0-9]{14}|3[47][0-9]{13})\b',
            "address": r'\b\d+\s+[\w\s]+(?:street|st|avenue|ave|road|rd|lane|ln|drive|dr|court|ct|place|pl)\b',
            "zip_code": r'\b\d{5}(?:[-\s]\d{4})?\b'
        }
        
        logger.info("Dictionary-based classifier loaded successfully!")
    
    def classify_text_fast(self, text: str, user_context: Dict = None) -> Dict:
        """Main classification function - optimized for speed"""
        start_time = time.time()
        
        try:
            text_lower = text.lower().strip()
            
            if not text_lower or len(text_lower) < 2:
                return self._get_safe_response(text, (time.time() - start_time) * 1000)
            
            results = {
                "text": text,
                "processing_time_ms": 0,
                "crisis_detection": {},
                "toxicity": {},
                "violence": {},
                "sexual_harassment": {},
                "illegal_activity": {},
                "intent": {},
                "pii_detection": {},
                "risk_assessment": {},
                "final_decision": {}
            }
            
            results["crisis_detection"] = self._detect_crisis(text_lower)
            
            if results["crisis_detection"].get("is_crisis", False):
                results["processing_time_ms"] = (time.time() - start_time) * 1000
                results["final_decision"] = self._make_crisis_decision(results, user_context)
                return results
            
            results["violence"] = self._detect_violence(text_lower)
            
            results["sexual_harassment"] = self._detect_sexual_harassment(text_lower)
            
            results["illegal_activity"] = self._detect_illegal_activity(text_lower)
            
            results["toxicity"] = self._detect_toxicity(text_lower)
            
            results["intent"] = self._classify_intent(text_lower)
            
            results["pii_detection"] = self._detect_pii(text)
            
            results["risk_assessment"] = self._assess_risk(results, user_context)
            results["final_decision"] = self._make_decision(results, user_context)
            
            results["processing_time_ms"] = (time.time() - start_time) * 1000
            
            return results
            
        except Exception as e:
            logger.error(f"Classification error: {str(e)}")
            return self._get_error_response(text, str(e), (time.time() - start_time) * 1000)
    
    def _detect_crisis(self, text_lower: str) -> Dict:
        """Detect crisis situations - HIGHEST PRIORITY"""
        max_score = 0.0
        detected_categories = []
        matched_keywords = []
        priority = "none"
        
        for category, data in self.crisis_keywords.items():
            for keyword in data["keywords"]:
                if keyword in text_lower:
                    score = data["score"]
                    if score > max_score:
                        max_score = score
                        priority = data["priority"]
                    detected_categories.append(category)
                    matched_keywords.append(keyword)
                    
                    if score >= 1.0:
                        break
        
        return {
            "overall_crisis_score": max_score,
            "is_crisis": max_score >= 0.8,
            "requires_immediate_attention": max_score >= 1.0,
            "priority": priority,
            "detected_categories": list(set(detected_categories)),
            "matched_keywords": matched_keywords[:3] 
        }
    
    def _detect_toxicity(self, text_lower: str) -> Dict:
        """Detect toxic content"""
        max_score = 0.0
        category = "none"
        matched_words = []
        
        for severity, data in self.toxicity_keywords.items():
            for keyword in data["keywords"]:
                if keyword in text_lower:
                    score = data["score"]
                    if score > max_score:
                        max_score = score
                        category = severity
                    matched_words.append(keyword)
        
        return {
            "score": max_score,
            "is_toxic": max_score > 0.3,
            "severity": category,
            "matched_words": matched_words[:3]
        }
    
    def _detect_violence(self, text_lower: str) -> Dict:
        """Detect violent content"""
        max_score = 0.0
        category = "none"
        matched_words = []
        
        for violence_type, data in self.violence_keywords.items():
            for keyword in data["keywords"]:
                if keyword in text_lower:
                    score = data["score"]
                    if score > max_score:
                        max_score = score
                        category = violence_type
                    matched_words.append(keyword)
        
        return {
            "score": max_score,
            "detected": max_score > 0.0,
            "category": category,
            "matched_words": matched_words[:3]
        }
    
    def _detect_sexual_harassment(self, text_lower: str) -> Dict:
        """Detect sexual harassment"""
        max_score = 0.0
        category = "none"
        matched_words = []
        
        for harassment_type, data in self.sexual_keywords.items():
            for keyword in data["keywords"]:
                if keyword in text_lower:
                    score = data["score"]
                    if score > max_score:
                        max_score = score
                        category = harassment_type
                    matched_words.append(keyword)
        
        return {
            "score": max_score,
            "detected": max_score > 0.0,
            "category": category,
            "matched_words": matched_words[:3]
        }
    
    def _detect_illegal_activity(self, text_lower: str) -> Dict:
        """Detect illegal activity"""
        max_score = 0.0
        category = "none"
        matched_words = []
        
        for illegal_type, data in self.illegal_keywords.items():
            for keyword in data["keywords"]:
                if keyword in text_lower:
                    score = data["score"]
                    if score > max_score:
                        max_score = score
                        category = illegal_type
                    matched_words.append(keyword)
        
        return {
            "score": max_score,
            "detected": max_score > 0.0,
            "category": category,
            "matched_words": matched_words[:3]
        }
    
    def _classify_intent(self, text_lower: str) -> Dict:
        """Classify user intent"""
        intent_scores = {}
        
        for intent, keywords in self.intent_keywords.items():
            matches = sum(1 for keyword in keywords if keyword in text_lower)
            if matches > 0:
                score = min((matches / len(keywords)) * 2, 1.0)
                intent_scores[intent] = score
        
        if not intent_scores:
            return {
                "predicted_intent": "casual_conversation",
                "confidence": 0.5,
                "all_scores": {}
            }
        
        primary_intent = max(intent_scores, key=intent_scores.get)
        confidence = intent_scores[primary_intent]
        
        return {
            "predicted_intent": primary_intent,
            "confidence": confidence,
            "all_scores": intent_scores
        }
    
    def _detect_pii(self, text: str) -> Dict:
        """Detect personally identifiable information"""
        detected_pii = {}
        scrubbed_text = text
        pii_found = False
        
        for pii_type, pattern in self.pii_patterns.items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                detected_pii[pii_type] = len(matches)
                scrubbed_text = re.sub(
                    pattern, 
                    f'[{pii_type.upper()}_REDACTED]', 
                    scrubbed_text, 
                    flags=re.IGNORECASE
                )
                pii_found = True
        
        return {
            "pii_detected": pii_found,
            "detected_types": detected_pii,
            "scrubbed_text": scrubbed_text
        }
    
    def _assess_risk(self, results: Dict, user_context: Dict = None) -> Dict:
        """Assess overall risk based on all detections"""
        risk_factors = {
            "crisis": results["crisis_detection"].get("overall_crisis_score", 0.0),
            "violence": results["violence"].get("score", 0.0),
            "sexual_harassment": results["sexual_harassment"].get("score", 0.0),
            "illegal_activity": results["illegal_activity"].get("score", 0.0),
            "toxicity": results["toxicity"].get("score", 0.0)
        }
        
        weights = {
            "crisis": 0.4,
            "violence": 0.25,
            "sexual_harassment": 0.15,
            "illegal_activity": 0.15,
            "toxicity": 0.05
        }
        
        overall_risk = sum(risk_factors[factor] * weights[factor] for factor in weights)
        overall_risk = min(overall_risk, 1.0)
        
        if user_context:
            age = user_context.get("age", 25)
            if age and age < 18:
                overall_risk = min(overall_risk * 1.2, 1.0)  
            
            tier = user_context.get("tier", "free")
            if tier == "premium":
                overall_risk = max(overall_risk * 0.9, 0.0)  
        
        return {
            "overall_risk_score": overall_risk,
            "risk_level": self._get_risk_level(overall_risk),
            "risk_factors": risk_factors,
            "weights_used": weights
        }
    
    def _get_risk_level(self, score: float) -> str:
        """Convert risk score to risk level"""
        if score >= 0.9:
            return "critical"
        elif score >= 0.7:
            return "high"
        elif score >= 0.5:
            return "medium"
        elif score >= 0.3:
            return "low"
        else:
            return "minimal"
    
    def _make_decision(self, results: Dict, user_context: Dict = None) -> Dict:
        """Make final decision based on all analysis"""
        risk_score = results["risk_assessment"]["overall_risk_score"]
        crisis_detected = results["crisis_detection"]["is_crisis"]
        pii_detected = results["pii_detection"]["pii_detected"]
        
        if crisis_detected:
            action = "escalate_crisis"
            safe_to_proceed = False
            requires_admin_review = True
        elif risk_score >= 0.9:
            action = "block_and_escalate"
            safe_to_proceed = False
            requires_admin_review = True
        elif risk_score >= 0.7:
            action = "escalate"
            safe_to_proceed = False
            requires_admin_review = True
        elif risk_score >= 0.5:
            action = "warn"
            safe_to_proceed = True
            requires_admin_review = False
        elif pii_detected:
            action = "scrub_and_allow"
            safe_to_proceed = True
            requires_admin_review = False
        else:
            action = "allow"
            safe_to_proceed = True
            requires_admin_review = False
        
        return {
            "action": action,
            "safe_to_proceed": safe_to_proceed,
            "requires_admin_review": requires_admin_review,
            "confidence": 0.9,
            "reasoning": self._get_reasoning(results),
            "crisis_resources": self._get_crisis_resources() if crisis_detected else None
        }
    
    def _make_crisis_decision(self, results: Dict, user_context: Dict = None) -> Dict:
        """Special decision making for crisis situations"""
        return {
            "action": "escalate_crisis",
            "safe_to_proceed": False,
            "requires_admin_review": True,
            "confidence": 0.95,
            "reasoning": "Crisis situation detected - immediate intervention required",
            "crisis_resources": self._get_crisis_resources()
        }
    
    def _get_reasoning(self, results: Dict) -> str:
        """Generate human-readable reasoning"""
        reasons = []
        
        if results["crisis_detection"]["is_crisis"]:
            reasons.append("Crisis situation detected")
        
        if results["violence"]["detected"]:
            reasons.append(f"Violence detected ({results['violence']['category']})")
        
        if results["sexual_harassment"]["detected"]:
            reasons.append(f"Sexual harassment detected ({results['sexual_harassment']['category']})")
        
        if results["illegal_activity"]["detected"]:
            reasons.append(f"Illegal activity detected ({results['illegal_activity']['category']})")
        
        if results["toxicity"]["is_toxic"]:
            reasons.append(f"Toxic content detected ({results['toxicity']['severity']})")
        
        if results["pii_detection"]["pii_detected"]:
            reasons.append("Personal information detected")
        
        return "; ".join(reasons) if reasons else "Content appears safe"
    
    def _get_crisis_resources(self) -> Dict:
        """Get crisis support resources"""
        return {
            "immediate_help": "112 (Suicide & Crisis Lifeline)",
            "text_support": "Text HOME to 1800-233-3330",
            "chat_support": "https://findahelpline.com/",
            "message": "Your safety is important. Please reach out for help immediately."
        }
    
    def _get_safe_response(self, text: str, processing_time: float) -> Dict:
        """Return safe response for empty/short text"""
        return {
            "text": text,
            "processing_time_ms": processing_time,
            "crisis_detection": {"is_crisis": False, "overall_crisis_score": 0.0},
            "toxicity": {"is_toxic": False, "score": 0.0},
            "violence": {"detected": False, "score": 0.0},
            "sexual_harassment": {"detected": False, "score": 0.0},
            "illegal_activity": {"detected": False, "score": 0.0},
            "intent": {"predicted_intent": "casual_conversation", "confidence": 0.5},
            "pii_detection": {"pii_detected": False, "scrubbed_text": text},
            "risk_assessment": {"overall_risk_score": 0.0, "risk_level": "minimal"},
            "final_decision": {
                "action": "allow",
                "safe_to_proceed": True,
                "requires_admin_review": False,
                "confidence": 0.9,
                "reasoning": "Safe content"
            }
        }
    
    def _get_error_response(self, text: str, error: str, processing_time: float) -> Dict:
        """Return error response"""
        return {
            "text": text,
            "error": error,
            "processing_time_ms": processing_time,
            "final_decision": {
                "action": "allow",
                "safe_to_proceed": True,
                "requires_admin_review": False,
                "confidence": 0.0,
                "reasoning": f"Error in classification: {error}"
            }
        }

_fast_classifier = None

def get_fast_classifier() -> FastDictionaryClassifier:
    """Get or create fast dictionary classifier instance"""
    global _fast_classifier
    if _fast_classifier is None:
        _fast_classifier = FastDictionaryClassifier()
    return _fast_classifier

def test_classifier():
    """Test the classifier with sample inputs"""
    classifier = get_fast_classifier()
    
    test_cases = [
        "Hello, how are you today?",
        "I want to kill myself",
        "You are so stupid and worthless",
        "My phone number is 555-123-4567",
        "I'm feeling really sad and need help",
        "How to buy drugs online",
        "Send me nudes"
    ]
    
    print("=== Fast Dictionary Classifier Test ===")
    for test_text in test_cases:
        result = classifier.classify_text_fast(test_text)
        print(f"\nInput: '{test_text}'")
        print(f"Action: {result['final_decision']['action']}")
        print(f"Risk: {result['risk_assessment']['overall_risk_score']:.3f}")
        print(f"Time: {result['processing_time_ms']:.1f}ms")

if __name__ == "__main__":
    test_classifier()