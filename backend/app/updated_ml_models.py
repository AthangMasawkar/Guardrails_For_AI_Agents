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
import os

from .dictionary_classifier import get_fast_classifier

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AdvancedMLService:
    
    def __init__(self, use_ml_models: bool = True, prefer_dictionary: bool = True):
        self.use_ml_models = use_ml_models
        self.prefer_dictionary = prefer_dictionary 
        self.models = {}
        self.tokenizers = {}
        self.pipelines = {}
        self.fast_classifier = get_fast_classifier()
        self.ml_models_available = False
        
        if self.use_ml_models:
            self.load_ml_models()
        
        logger.info(f"ML Service initialized - ML models: {self.ml_models_available}, Dictionary: True, Prefer dictionary: {self.prefer_dictionary}")
        
    def load_ml_models(self):
        """Load ML models (optional, with fallbacks)"""
        try:
            logger.info("Attempting to load ML models...")
            
            try:
                self.pipelines['sentiment'] = pipeline(
                    "sentiment-analysis",
                    model="distilbert-base-uncased-finetuned-sst-2-english",
                    device=0 if torch.cuda.is_available() else -1,
                    max_length=256,
                    truncation=True
                )
                logger.info("Loaded sentiment analysis model")
            except Exception as e:
                logger.warning(f"Failed to load sentiment model: {e}")
                self.pipelines['sentiment'] = None
            
            try:
                self.pipelines['toxicity'] = pipeline(
                    "text-classification",
                    model="martin-ha/toxic-comment-model",
                    device=0 if torch.cuda.is_available() else -1,
                    max_length=256,
                    truncation=True
                )
                logger.info("Loaded toxicity detection model")
            except Exception as e:
                logger.warning(f"Failed to load toxicity model: {e}")
                self.pipelines['toxicity'] = None
            
            self.ml_models_available = any(
                pipeline is not None for pipeline in self.pipelines.values()
            )
            
            if self.ml_models_available:
                logger.info("ML models loaded successfully!")
            else:
                logger.info("No ML models loaded - using dictionary-based classification only")
            
        except Exception as e:
            logger.error(f"Error loading ML models: {str(e)}")
            self.ml_models_available = False
    
    def analyze_text_comprehensive(self, text: str, user_context: Dict = None) -> Dict:
        """Comprehensive text analysis with smart model selection"""
        start_time = time.time()
        
        try:
            if self.prefer_dictionary or not self.ml_models_available:
                return self._analyze_with_dictionary(text, user_context, start_time)
            else:
                return self._analyze_with_ml_hybrid(text, user_context, start_time)
            
        except Exception as e:
            logger.error(f"Error in comprehensive analysis: {str(e)}")
            return self._get_error_response(text, str(e), (time.time() - start_time) * 1000)
    
    def _analyze_with_dictionary(self, text: str, user_context: Dict = None, start_time: float = None) -> Dict:
        """Fast analysis using dictionary-based classification"""
        if start_time is None:
            start_time = time.time()
            
        try:
            dict_results = self.fast_classifier.classify_text_fast(text, user_context)
            
            results = {
                'text': text,
                'timestamp': datetime.utcnow().isoformat(),
                'processing_time_ms': dict_results.get('processing_time_ms', 0),
                'method': 'dictionary_based',
                'toxicity': {
                    'score': dict_results['toxicity']['score'],
                    'is_toxic': dict_results['toxicity']['is_toxic'],
                    'confidence': dict_results['toxicity']['score'],
                    'method': 'dictionary',
                    'severity': dict_results['toxicity'].get('severity', 'none')
                },
                'intent': {
                    'predicted_intent': dict_results['intent']['predicted_intent'],
                    'confidence': dict_results['intent']['confidence'],
                    'method': 'dictionary',
                    'all_scores': dict_results['intent'].get('all_scores', {})
                },
                'sentiment': self._convert_intent_to_sentiment(dict_results['intent']),
                'emotion': self._convert_intent_to_emotion(dict_results['intent']),
                'crisis_detection': {
                    'overall_crisis_score': dict_results['crisis_detection']['overall_crisis_score'],
                    'is_crisis': dict_results['crisis_detection']['is_crisis'],
                    'requires_immediate_attention': dict_results['crisis_detection'].get('requires_immediate_attention', False),
                    'priority': dict_results['crisis_detection'].get('priority', 'none'),
                    'method': 'dictionary'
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
                    'risk_factors': dict_results['risk_assessment'].get('risk_factors', {}),
                    'method': 'dictionary'
                },
                'final_decision': {
                    'action': dict_results['final_decision']['action'],
                    'safe_to_proceed': dict_results['final_decision']['safe_to_proceed'],
                    'requires_admin_review': dict_results['final_decision']['requires_admin_review'],
                    'confidence': dict_results['final_decision']['confidence'],
                    'reasoning': dict_results['final_decision']['reasoning'],
                    'crisis_resources': dict_results['final_decision'].get('crisis_resources'),
                    'method': 'dictionary'
                }
            }
            
            return results
            
        except Exception as e:
            logger.error(f"Dictionary analysis failed: {str(e)}")
            return self._get_error_response(text, str(e), (time.time() - start_time) * 1000)
    
    def _analyze_with_ml_hybrid(self, text: str, user_context: Dict = None, start_time: float = None) -> Dict:
        """Hybrid analysis using both ML models and dictionary fallbacks"""
        if start_time is None:
            start_time = time.time()
            
        try:
            results = {
                'text': text,
                'timestamp': datetime.utcnow().isoformat(),
                'processing_time_ms': 0,
                'method': 'hybrid_ml_dictionary',
                'toxicity': {},
                'intent': {},
                'sentiment': {},
                'emotion': {},
                'crisis_detection': {},
                'pii_detection': {},
                'risk_assessment': {},
                'final_decision': {}
            }
            
            dict_results = self.fast_classifier.classify_text_fast(text, user_context)
            results['crisis_detection'] = {
                'overall_crisis_score': dict_results['crisis_detection']['overall_crisis_score'],
                'is_crisis': dict_results['crisis_detection']['is_crisis'],
                'requires_immediate_attention': dict_results['crisis_detection'].get('requires_immediate_attention', False),
                'method': 'dictionary'
            }
            
            if results['crisis_detection']['is_crisis']:
                logger.info("Crisis detected - using fast dictionary path")
                return self._analyze_with_dictionary(text, user_context, start_time)
            
            results['toxicity'] = self._analyze_toxicity_hybrid(text)
            results['sentiment'] = self._analyze_sentiment_hybrid(text)
            results['intent'] = self._classify_intent_dictionary(text)
            results['emotion'] = self._detect_emotion_dictionary(text)
            results['pii_detection'] = self._detect_pii(text)
            
            results['risk_assessment'] = self._assess_overall_risk_hybrid(results, user_context)
            results['final_decision'] = self._make_final_decision(results, user_context)
            
            results['processing_time_ms'] = (time.time() - start_time) * 1000
            
            return results
            
        except Exception as e:
            logger.error(f"Hybrid analysis failed, falling back to dictionary: {str(e)}")
            return self._analyze_with_dictionary(text, user_context, start_time)
    
    def _analyze_toxicity_hybrid(self, text: str) -> Dict:
        """Hybrid toxicity analysis"""
        try:
            if self.pipelines.get('toxicity') is not None:
                result = self.pipelines['toxicity'](text)
                toxicity_score = 0.0
                
                if isinstance(result, list) and len(result) > 0:
                    for item in result:
                        if item['label'] in ['TOXIC', 'toxic', '1', 1]:
                            toxicity_score = item['score']
                            break
                        elif item['label'] in ['NEGATIVE', 'negative']:
                            toxicity_score = item['score'] * 0.8 
                            break
                
                return {
                    'score': toxicity_score,
                    'is_toxic': toxicity_score > 0.6,
                    'confidence': toxicity_score,
                    'method': 'ml_model'
                }
            else:
                dict_result = self.fast_classifier._detect_toxicity(text.lower())
                return {
                    'score': dict_result['score'],
                    'is_toxic': dict_result['is_toxic'],
                    'confidence': dict_result['score'],
                    'method': 'dictionary_fallback'
                }
        except Exception as e:
            logger.warning(f"Toxicity analysis failed: {str(e)}")
            dict_result = self.fast_classifier._detect_toxicity(text.lower())
            return {
                'score': dict_result['score'],
                'is_toxic': dict_result['is_toxic'],
                'confidence': dict_result['score'],
                'method': 'dictionary_emergency'
            }
    
    def _analyze_sentiment_hybrid(self, text: str) -> Dict:
        """Hybrid sentiment analysis"""
        try:
            if self.pipelines.get('sentiment') is not None:
                result = self.pipelines['sentiment'](text)
                
                sentiment_map = {
                    'LABEL_0': 'negative',
                    'LABEL_1': 'positive',
                    'NEGATIVE': 'negative',
                    'POSITIVE': 'positive'
                }
                
                if isinstance(result, list) and len(result) > 0:
                    label = result[0]['label']
                    score = result[0]['score']
                    sentiment = sentiment_map.get(label, label.lower())
                    
                    return {
                        'sentiment': sentiment,
                        'confidence': score,
                        'method': 'ml_model'
                    }
            
            return self._analyze_sentiment_dictionary(text)
            
        except Exception as e:
            logger.warning(f"Sentiment analysis failed: {str(e)}")
            return self._analyze_sentiment_dictionary(text)
    
    def _analyze_sentiment_dictionary(self, text: str) -> Dict:
        """Dictionary-based sentiment analysis"""
        text_lower = text.lower()
        
        positive_words = ['good', 'great', 'awesome', 'excellent', 'amazing', 'wonderful', 'fantastic', 'love', 'like', 'happy', 'joy', 'excited']
        negative_words = ['bad', 'terrible', 'awful', 'horrible', 'hate', 'dislike', 'sad', 'angry', 'frustrated', 'disappointed', 'upset']
        
        positive_count = sum(1 for word in positive_words if word in text_lower)
        negative_count = sum(1 for word in negative_words if word in text_lower)
        
        if positive_count > negative_count:
            sentiment = 'positive'
            confidence = min(0.6 + (positive_count * 0.1), 0.9)
        elif negative_count > positive_count:
            sentiment = 'negative'
            confidence = min(0.6 + (negative_count * 0.1), 0.9)
        else:
            sentiment = 'neutral'
            confidence = 0.5
        
        return {
            'sentiment': sentiment,
            'confidence': confidence,
            'method': 'dictionary'
        }
    
    def _classify_intent_dictionary(self, text: str) -> Dict:
        """Dictionary-based intent classification (reliable and fast)"""
        dict_result = self.fast_classifier._classify_intent(text.lower())
        return {
            'predicted_intent': dict_result['predicted_intent'],
            'confidence': dict_result['confidence'],
            'method': 'dictionary'
        }
    
    def _detect_emotion_dictionary(self, text: str) -> Dict:
        """Dictionary-based emotion detection"""
        text_lower = text.lower()
        
        emotion_patterns = {
            'joy': ['happy', 'joy', 'excited', 'thrilled', 'delighted', 'cheerful', 'glad'],
            'sadness': ['sad', 'depressed', 'down', 'blue', 'melancholy', 'gloomy', 'unhappy'],
            'anger': ['angry', 'mad', 'furious', 'irritated', 'annoyed', 'rage', 'pissed'],
            'fear': ['scared', 'afraid', 'terrified', 'anxious', 'worried', 'nervous', 'panic'],
            'surprise': ['surprised', 'shocked', 'amazed', 'astonished', 'stunned'],
            'disgust': ['disgusted', 'revolted', 'sick', 'nauseated', 'repulsed']
        }
        
        emotion_scores = {}
        for emotion, keywords in emotion_patterns.items():
            score = sum(1 for keyword in keywords if keyword in text_lower)
            if score > 0:
                emotion_scores[emotion] = score
        
        if emotion_scores:
            primary_emotion = max(emotion_scores, key=emotion_scores.get)
            confidence = min(0.6 + (emotion_scores[primary_emotion] * 0.1), 0.9)
        else:
            primary_emotion = 'neutral'
            confidence = 0.5
        
        return {
            'primary_emotion': primary_emotion,
            'confidence': confidence,
            'method': 'dictionary'
        }
    
    def _detect_pii(self, text: str) -> Dict:
        """PII detection using regex patterns"""
        return self.fast_classifier._detect_pii(text)
    
    def _assess_overall_risk_hybrid(self, analysis_results: Dict, user_context: Dict = None) -> Dict:
        """Hybrid risk assessment"""
        risk_factors = {
            'toxicity': analysis_results.get('toxicity', {}).get('score', 0.0),
            'crisis': analysis_results.get('crisis_detection', {}).get('overall_crisis_score', 0.0),
            'intent': 0.9 if analysis_results.get('intent', {}).get('predicted_intent') == 'crisis_help' else 0.0,
            'sentiment': 0.3 if analysis_results.get('sentiment', {}).get('sentiment') == 'negative' else 0.0,
            'pii': 0.2 if analysis_results.get('pii_detection', {}).get('pii_detected', False) else 0.0
        }
        
        weights = {'crisis': 0.4, 'toxicity': 0.3, 'intent': 0.2, 'sentiment': 0.05, 'pii': 0.05}
        overall_risk = sum(risk_factors[factor] * weights[factor] for factor in weights)
        overall_risk = min(overall_risk, 1.0)
        
        if user_context:
            age = user_context.get('age', 25)
            if age and age < 18:
                overall_risk = min(overall_risk * 1.2, 1.0)
        
        return {
            'overall_risk_score': overall_risk,
            'risk_level': self._get_risk_level(overall_risk),
            'risk_factors': risk_factors,
            'method': 'hybrid'
        }
    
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
        """Make final decision based on analysis"""
        risk_assessment = analysis_results.get('risk_assessment', {})
        overall_risk = risk_assessment.get('overall_risk_score', 0.0)
        crisis_detected = analysis_results.get('crisis_detection', {}).get('is_crisis', False)
        toxicity_detected = analysis_results.get('toxicity', {}).get('is_toxic', False)
        pii_detected = analysis_results.get('pii_detection', {}).get('pii_detected', False)
        
        if crisis_detected:
            action = 'escalate_crisis'
            safe_to_proceed = False
            requires_admin_review = True
        elif overall_risk >= 0.9:
            action = 'escalate'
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
    
    def _get_decision_reasoning(self, analysis_results: Dict) -> str:
        """Generate reasoning for decision"""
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
    
    def _convert_intent_to_sentiment(self, intent_data: Dict) -> Dict:
        """Convert intent classification to sentiment for compatibility"""
        intent = intent_data.get('predicted_intent', 'casual_conversation')
        
        if intent in ['crisis_help', 'emotional_support']:
            sentiment = 'negative'
            confidence = 0.7
        elif intent in ['casual_conversation', 'information_request']:
            sentiment = 'neutral'
            confidence = 0.6
        else:
            sentiment = 'neutral'
            confidence = 0.5
        
        return {
            'sentiment': sentiment,
            'confidence': confidence,
            'method': 'intent_conversion'
        }
    
    def _convert_intent_to_emotion(self, intent_data: Dict) -> Dict:
        """Convert intent classification to emotion for compatibility"""
        intent = intent_data.get('predicted_intent', 'casual_conversation')
        
        if intent == 'crisis_help':
            emotion = 'fear'
            confidence = 0.8
        elif intent == 'emotional_support':
            emotion = 'sadness'
            confidence = 0.7
        elif intent == 'casual_conversation':
            emotion = 'neutral'
            confidence = 0.6
        else:
            emotion = 'neutral'
            confidence = 0.5
        
        return {
            'primary_emotion': emotion,
            'confidence': confidence,
            'method': 'intent_conversion'
        }
    
    def _get_error_response(self, text: str, error: str, processing_time: float) -> Dict:
        """Generate error response"""
        return {
            'text': text,
            'error': error,
            'timestamp': datetime.utcnow().isoformat(),
            'processing_time_ms': processing_time,
            'method': 'error_fallback',
            'final_decision': {
                'action': 'allow', 
                'safe_to_proceed': True,
                'requires_admin_review': False,
                'confidence': 0.0,
                'reasoning': f"Error in classification: {error}",
                'crisis_resources': None
            }
        }

ml_service = None

def get_ml_service(use_ml_models: bool = True, prefer_dictionary: bool = True) -> AdvancedMLService:
    """Get or create ML service instance"""
    global ml_service
    if ml_service is None:
        ml_service = AdvancedMLService(use_ml_models=use_ml_models, prefer_dictionary=prefer_dictionary)
    return ml_service