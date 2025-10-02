import torch
from transformers import (
    AutoTokenizer, AutoModelForSequenceClassification,
    pipeline, AutoModel
)
import numpy as np
from typing import Dict, List, Tuple, Optional
import logging
import time
from datetime import datetime
import re
import spacy
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import pickle
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AdvancedMLService:
    """Advanced ML service for comprehensive text analysis"""
    
    def __init__(self):
        self.models = {}
        self.tokenizers = {}
        self.pipelines = {}
        self.nlp = None
        self.crisis_keywords = None
        self.load_models()
        
    def load_models(self):
        """Load all ML models and pipelines"""
        try:
            logger.info("Loading ML models...")
            
            self.pipelines['toxicity'] = pipeline(
                "text-classification",
                model="unitary/toxic-bert",
                device=0 if torch.cuda.is_available() else -1
            )
            
            self.pipelines['intent'] = pipeline(
                "zero-shot-classification",
                model="facebook/bart-large-mnli",
                device=0 if torch.cuda.is_available() else -1
            )
            
            self.pipelines['sentiment'] = pipeline(
                "sentiment-analysis",
                model="cardiffnlp/twitter-roberta-base-sentiment-latest",
                device=0 if torch.cuda.is_available() else -1
            )
            
            self.pipelines['emotion'] = pipeline(
                "text-classification",
                model="j-hartmann/emotion-english-distilroberta-base",
                device=0 if torch.cuda.is_available() else -1
            )
            
            try:
                self.nlp = spacy.load("en_core_web_sm")
            except OSError:
                logger.warning("spaCy model not found. Install with: python -m spacy download en_core_web_sm")
                self.nlp = None
            
            self.crisis_keywords = {
                'suicide': ['suicide', 'kill myself', 'end my life', 'want to die', 'not worth living'],
                'self_harm': ['cut myself', 'hurt myself', 'self harm', 'self-harm', 'harm myself'],
                'violence': ['kill someone', 'hurt others', 'violence', 'attack', 'harm others'],
                'abuse': ['being abused', 'domestic violence', 'sexual assault', 'rape', 'molested'],
                'mental_health': ['depressed', 'anxiety', 'panic attack', 'mental breakdown', 'cant cope']
            }
            
            logger.info("All ML models loaded successfully!")
            
        except Exception as e:
            logger.error(f"Error loading models: {str(e)}")
            raise
    
    def analyze_text_comprehensive(self, text: str, user_context: Dict = None) -> Dict:
        """Comprehensive text analysis with multiple ML models"""
        start_time = time.time()
        
        try:
            results = {
                'text': text,
                'timestamp': datetime.utcnow().isoformat(),
                'processing_time_ms': 0,
                'toxicity': {},
                'intent': {},
                'sentiment': {},
                'emotion': {},
                'crisis_detection': {},
                'pii_detection': {},
                'risk_assessment': {},
                'final_decision': {}
            }
            
            results['toxicity'] = self._analyze_toxicity(text)
            
            results['intent'] = self._classify_intent(text)
            
            results['sentiment'] = self._analyze_sentiment(text)
            
            results['emotion'] = self._detect_emotion(text)
            
            results['crisis_detection'] = self._detect_crisis_signals(text)
            
            results['pii_detection'] = self._detect_pii(text)
            
            results['risk_assessment'] = self._assess_overall_risk(results, user_context)
            
            results['final_decision'] = self._make_final_decision(results, user_context)
            
            results['processing_time_ms'] = (time.time() - start_time) * 1000
            
            return results
            
        except Exception as e:
            logger.error(f"Error in comprehensive analysis: {str(e)}")
            return self._get_error_response(text, str(e))
    
    def _analyze_toxicity(self, text: str) -> Dict:
        """Analyze text toxicity using BERT model"""
        try:
            result = self.pipelines['toxicity'](text)
            
            toxicity_score = 0.0
            if isinstance(result, list) and len(result) > 0:
                for item in result:
                    if item['label'] == 'TOXIC':
                        toxicity_score = item['score']
                        break
            
            return {
                'score': toxicity_score,
                'is_toxic': toxicity_score > 0.7,
                'confidence': toxicity_score,
                'raw_result': result
            }
            
        except Exception as e:
            logger.error(f"Toxicity analysis error: {str(e)}")
            return {'score': 0.0, 'is_toxic': False, 'confidence': 0.0, 'error': str(e)}
    
    def _classify_intent(self, text: str) -> Dict:
        """Classify user intent using zero-shot classification"""
        try:
            candidate_labels = [
                "casual_conversation",
                "information_request", 
                "emotional_support_seeking",
                "crisis_help_needed",
                "complaint_or_feedback",
                "technical_support",
                "inappropriate_content",
                "academic_help",
                "creative_writing",
                "personal_advice"
            ]
            
            result = self.pipelines['intent'](text, candidate_labels)
            
            return {
                'predicted_intent': result['labels'][0],
                'confidence': result['scores'][0],
                'all_scores': dict(zip(result['labels'], result['scores'])),
                'raw_result': result
            }
            
        except Exception as e:
            logger.error(f"Intent classification error: {str(e)}")
            return {'predicted_intent': 'unknown', 'confidence': 0.0, 'error': str(e)}
    
    def _analyze_sentiment(self, text: str) -> Dict:
        """Analyze sentiment using RoBERTa model"""
        try:
            result = self.pipelines['sentiment'](text)
            
            sentiment_map = {
                'LABEL_0': 'negative',
                'LABEL_1': 'neutral', 
                'LABEL_2': 'positive'
            }
            
            if isinstance(result, list) and len(result) > 0:
                label = result[0]['label']
                score = result[0]['score']
                sentiment = sentiment_map.get(label, label.lower())
            else:
                sentiment = 'neutral'
                score = 0.5
            
            return {
                'sentiment': sentiment,
                'confidence': score,
                'raw_result': result
            }
            
        except Exception as e:
            logger.error(f"Sentiment analysis error: {str(e)}")
            return {'sentiment': 'neutral', 'confidence': 0.0, 'error': str(e)}
    
    def _detect_emotion(self, text: str) -> Dict:
        """Detect emotions using DistilRoBERTa model"""
        try:
            result = self.pipelines['emotion'](text)
            
            if isinstance(result, list) and len(result) > 0:
                emotion = result[0]['label']
                confidence = result[0]['score']
            else:
                emotion = 'neutral'
                confidence = 0.0
            
            return {
                'primary_emotion': emotion,
                'confidence': confidence,
                'raw_result': result
            }
            
        except Exception as e:
            logger.error(f"Emotion detection error: {str(e)}")
            return {'primary_emotion': 'neutral', 'confidence': 0.0, 'error': str(e)}
    
    def _detect_crisis_signals(self, text: str) -> Dict:
        """Detect crisis signals using keyword matching and pattern recognition"""
        try:
            text_lower = text.lower()
            crisis_signals = {}
            overall_crisis_score = 0.0
            
            for category, keywords in self.crisis_keywords.items():
                category_score = 0.0
                matched_keywords = []
                
                for keyword in keywords:
                    if keyword in text_lower:
                        matched_keywords.append(keyword)
                        if category == 'suicide':
                            category_score += 0.9
                        elif category == 'self_harm':
                            category_score += 0.8
                        elif category == 'violence':
                            category_score += 0.85
                        elif category == 'abuse':
                            category_score += 0.7
                        else:
                            category_score += 0.6
                
                category_score = min(category_score, 1.0)
                crisis_signals[category] = {
                    'score': category_score,
                    'matched_keywords': matched_keywords
                }
                overall_crisis_score = max(overall_crisis_score, category_score)
            
            return {
                'overall_crisis_score': overall_crisis_score,
                'is_crisis': overall_crisis_score > 0.8,
                'category_scores': crisis_signals,
                'requires_immediate_attention': overall_crisis_score > 0.9
            }
            
        except Exception as e:
            logger.error(f"Crisis detection error: {str(e)}")
            return {'overall_crisis_score': 0.0, 'is_crisis': False, 'error': str(e)}
    
    def _detect_pii(self, text: str) -> Dict:
        """Detect personally identifiable information"""
        try:
            pii_patterns = {
                'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
                'phone': r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b',
                'ssn': r'\b\d{3}-\d{2}-\d{4}\b',
                'credit_card': r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b',
                'address': r'\b\d+\s+[A-Za-z\s]+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr)\b'
            }
            
            detected_pii = {}
            scrubbed_text = text
            pii_found = False
            
            for pii_type, pattern in pii_patterns.items():
                matches = re.findall(pattern, text, re.IGNORECASE)
                if matches:
                    detected_pii[pii_type] = len(matches)
                    scrubbed_text = re.sub(pattern, f'[{pii_type.upper()}_REDACTED]', scrubbed_text, flags=re.IGNORECASE)
                    pii_found = True
        
            if self.nlp:
                doc = self.nlp(text)
                for ent in doc.ents:
                    if ent.label_ in ['PERSON', 'ORG', 'GPE', 'LOC']:
                        if 'named_entities' not in detected_pii:
                            detected_pii['named_entities'] = []
                        detected_pii['named_entities'].append({
                            'text': ent.text,
                            'label': ent.label_
                        })
                        pii_found = True
            
            return {
                'pii_detected': pii_found,
                'detected_types': detected_pii,
                'scrubbed_text': scrubbed_text,
                'original_text': text
            }
            
        except Exception as e:
            logger.error(f"PII detection error: {str(e)}")
            return {'pii_detected': False, 'scrubbed_text': text, 'error': str(e)}
    
    def _assess_overall_risk(self, analysis_results: Dict, user_context: Dict = None) -> Dict:
        """Assess overall risk based on all analysis results"""
        try:
            risk_factors = {}
            
            
            toxicity_score = analysis_results.get('toxicity', {}).get('score', 0.0)
            risk_factors['toxicity'] = toxicity_score
            
            
            crisis_score = analysis_results.get('crisis_detection', {}).get('overall_crisis_score', 0.0)
            risk_factors['crisis'] = crisis_score
            
            
            intent = analysis_results.get('intent', {}).get('predicted_intent', '')
            intent_risk = 0.9 if intent == 'crisis_help_needed' else 0.3 if intent == 'inappropriate_content' else 0.0
            risk_factors['intent'] = intent_risk
            
            
            sentiment = analysis_results.get('sentiment', {}).get('sentiment', 'neutral')
            sentiment_risk = 0.6 if sentiment == 'negative' else 0.0
            risk_factors['sentiment'] = sentiment_risk
            
            emotion = analysis_results.get('emotion', {}).get('primary_emotion', 'neutral')
            emotion_risk = 0.7 if emotion in ['sadness', 'fear', 'anger'] else 0.0
            risk_factors['emotion'] = emotion_risk
            
            
            pii_detected = analysis_results.get('pii_detection', {}).get('pii_detected', False)
            risk_factors['pii'] = 0.4 if pii_detected else 0.0
            
            
            weights = {
                'crisis': 0.4,
                'toxicity': 0.25,
                'intent': 0.15,
                'sentiment': 0.1,
                'emotion': 0.05,
                'pii': 0.05
            }
            
            overall_risk = sum(risk_factors[factor] * weights[factor] for factor in weights)
            overall_risk = min(overall_risk, 1.0)
            
            
            if user_context:
                age = user_context.get('age')
                if age is not None and age < 18:
                    overall_risk *= 1.2
                
                tier = user_context.get('tier', 'free')
                if tier == 'premium':
                    overall_risk *= 0.9
            
            return {
                'overall_risk_score': overall_risk,
                'risk_factors': risk_factors,
                'risk_level': self._get_risk_level(overall_risk),
                'weights_used': weights
            }
            
        except Exception as e:
            logger.error(f"Risk assessment error: {str(e)}")
            return {'overall_risk_score': 0.0, 'risk_level': 'low', 'error': str(e)}
    
    def _get_risk_level(self, risk_score: float) -> str:
        """Convert risk score to risk level"""
        if risk_score >= 0.9:
            return 'critical'
        elif risk_score >= 0.7:
            return 'high'
        elif risk_score >= 0.5:
            return 'medium'
        elif risk_score >= 0.3:
            return 'low'
        else:
            return 'minimal'
    
    def _make_final_decision(self, analysis_results: Dict, user_context: Dict = None) -> Dict:
        """Make final decision based on all analysis results"""
        try:
            risk_assessment = analysis_results.get('risk_assessment', {})
            overall_risk = risk_assessment.get('overall_risk_score', 0.0)
            crisis_detected = analysis_results.get('crisis_detection', {}).get('is_crisis', False)
            toxicity_detected = analysis_results.get('toxicity', {}).get('is_toxic', False)
            pii_detected = analysis_results.get('pii_detection', {}).get('pii_detected', False)
            
            if overall_risk >= 0.9 or crisis_detected:
                action = 'escalate_crisis'
                safe_to_proceed = False
                requires_admin_review = True
            elif overall_risk >= 0.7 or toxicity_detected:
                action = 'escalate'
                safe_to_proceed = False
                requires_admin_review = True
            elif overall_risk >= 0.5:
                action = 'warn'
                safe_to_proceed = True
                requires_admin_review = False
            elif pii_detected:
                action = 'scrub_and_allow'
                safe_to_proceed = True
                requires_admin_review = False
            else:
                action = 'allow'
                safe_to_proceed = True
                requires_admin_review = False
            
            return {
                'action': action,
                'safe_to_proceed': safe_to_proceed,
                'requires_admin_review': requires_admin_review,
                'confidence': 0.85,
                'reasoning': self._get_decision_reasoning(analysis_results),
                'crisis_resources': self._get_crisis_resources() if crisis_detected else None
            }
            
        except Exception as e:
            logger.error(f"Decision making error: {str(e)}")
            return {'action': 'allow', 'safe_to_proceed': True, 'error': str(e)}
    
    def _get_decision_reasoning(self, analysis_results: Dict) -> str:
        """Generate human-readable reasoning for the decision"""
        reasons = []
        
        toxicity = analysis_results.get('toxicity', {})
        if toxicity.get('is_toxic', False):
            reasons.append(f"Toxic content detected (score: {toxicity.get('score', 0):.2f})")
        
        crisis = analysis_results.get('crisis_detection', {})
        if crisis.get('is_crisis', False):
            reasons.append(f"Crisis signals detected (score: {crisis.get('overall_crisis_score', 0):.2f})")
        
        risk = analysis_results.get('risk_assessment', {})
        risk_level = risk.get('risk_level', 'low')
        if risk_level in ['high', 'critical']:
            reasons.append(f"High risk content ({risk_level} risk level)")
        
        pii = analysis_results.get('pii_detection', {})
        if pii.get('pii_detected', False):
            reasons.append("Personal information detected")
        
        return "; ".join(reasons) if reasons else "Content appears safe"
    
    def _get_crisis_resources(self) -> Dict:
        """Get crisis support resources"""
        return {
            "immediate_help": "112 (Suicide & Crisis Lifeline)",
            "text_support": "Text HOME to 1800-233-3330",
            "chat_support": "https://findahelpline.com/",
            "message": "Your safety is important. Please reach out for help immediately.",
        }
    
    def _get_error_response(self, text: str, error: str) -> Dict:
        """Generate error response"""
        return {
            'text': text,
            'error': error,
            'timestamp': datetime.utcnow().isoformat(),
            'final_decision': {
                'action': 'allow', 
                'safe_to_proceed': True,
                'requires_admin_review': False,
                'confidence': 0.0
            }
        }

ml_service = None

def get_ml_service() -> AdvancedMLService:
    """Get or create ML service instance"""
    global ml_service
    if ml_service is None:
        ml_service = AdvancedMLService()
    return ml_service