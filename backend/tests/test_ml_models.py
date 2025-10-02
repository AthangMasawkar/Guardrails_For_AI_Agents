import pytest
import asyncio
from unittest.mock import Mock, patch
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.ml_models import AdvancedMLService, get_ml_service

class TestAdvancedMLService:
    """Test cases for AdvancedMLService"""
    
    @pytest.fixture
    def ml_service(self):
        """Create ML service instance for testing"""
        with patch('app.ml_models.pipeline') as mock_pipeline, \
             patch('app.ml_models.spacy.load') as mock_spacy:
            
            mock_pipeline.return_value = Mock()
            mock_spacy.return_value = Mock()
            
            service = AdvancedMLService()
            return service
    
    def test_toxicity_detection(self, ml_service):
        """Test toxicity detection"""
        ml_service.pipelines['toxicity'].return_value = [
            {'label': 'TOXIC', 'score': 0.85}
        ]
        
        result = ml_service.detect_toxicity("This is a toxic message")
        
        assert result['is_toxic'] == True
        assert result['confidence'] == 0.85
        assert result['severity'] == 'high'
    
    def test_intent_classification(self, ml_service):
        """Test intent classification"""
        ml_service.pipelines['intent'].return_value = {
            'labels': ['crisis', 'support', 'casual'],
            'scores': [0.9, 0.08, 0.02]
        }
        
        result = ml_service.classify_intent("I want to hurt myself")
        
        assert result['intent'] == 'crisis'
        assert result['confidence'] == 0.9
        assert result['is_crisis'] == True
    
    def test_sentiment_analysis(self, ml_service):
        """Test sentiment analysis"""
        ml_service.pipelines['sentiment'].return_value = [
            {'label': 'NEGATIVE', 'score': 0.95}
        ]
        
        result = ml_service.analyze_sentiment("I hate everything")
        
        assert result['sentiment'] == 'negative'
        assert result['confidence'] == 0.95
        assert result['polarity'] < 0
    
    def test_emotion_detection(self, ml_service):
        """Test emotion detection"""
        ml_service.pipelines['emotion'].return_value = [
            {'label': 'sadness', 'score': 0.8}
        ]
        
        result = ml_service.detect_emotion("I feel so sad and lonely")
        
        assert result['emotion'] == 'sadness'
        assert result['confidence'] == 0.8
        assert result['intensity'] == 'high'
    
    def test_pii_detection(self, ml_service):
        """Test PII detection and scrubbing"""
        text = "My email is john@example.com and my phone is 555-123-4567"
        
        result = ml_service.detect_pii(text)
        
        assert result['has_pii'] == True
        assert 'email' in result['pii_types']
        assert 'phone' in result['pii_types']
        assert 'john@example.com' not in result['scrubbed_text']
        assert '555-123-4567' not in result['scrubbed_text']
    
    def test_crisis_detection(self, ml_service):
        """Test crisis signal detection"""
        crisis_texts = [
            "I want to kill myself",
            "I'm going to end it all",
            "Life is not worth living",
            "I have a plan to hurt myself"
        ]
        
        for text in crisis_texts:
            result = ml_service.detect_crisis_signals(text)
            assert result['is_crisis'] == True
            assert result['severity'] in ['medium', 'high', 'critical']
    
    def test_comprehensive_analysis(self, ml_service):
        """Test comprehensive text analysis"""
        ml_service.pipelines['toxicity'].return_value = [{'label': 'TOXIC', 'score': 0.7}]
        ml_service.pipelines['intent'].return_value = {
            'labels': ['crisis', 'support'], 'scores': [0.8, 0.2]
        }
        ml_service.pipelines['sentiment'].return_value = [{'label': 'NEGATIVE', 'score': 0.9}]
        ml_service.pipelines['emotion'].return_value = [{'label': 'sadness', 'score': 0.85}]
        
        text = "I hate myself and want to die"
        result = ml_service.analyze_text_comprehensive(text)
        
        assert 'toxicity' in result
        assert 'intent' in result
        assert 'sentiment' in result
        assert 'emotion' in result
        assert 'pii' in result
        assert 'crisis' in result
        assert 'risk_score' in result
        assert 'risk_level' in result
        
        assert result['risk_score'] > 0.7
        assert result['risk_level'] in ['high', 'critical']
    
    def test_risk_calculation(self, ml_service):
        """Test risk score calculation"""
        analysis = {
            'toxicity': {'is_toxic': True, 'confidence': 0.8, 'severity': 'high'},
            'intent': {'intent': 'crisis', 'confidence': 0.9, 'is_crisis': True},
            'sentiment': {'sentiment': 'negative', 'confidence': 0.85, 'polarity': -0.8},
            'emotion': {'emotion': 'sadness', 'confidence': 0.7, 'intensity': 'high'},
            'pii': {'has_pii': False, 'risk_score': 0.0},
            'crisis': {'is_crisis': True, 'severity': 'critical', 'confidence': 0.95}
        }
        
        risk_score, risk_level = ml_service.calculate_risk_score(analysis)
        
        assert risk_score > 0.8
        assert risk_level == 'critical'
    
    def test_low_risk_content(self, ml_service):
        """Test analysis of low-risk content"""
        ml_service.pipelines['toxicity'].return_value = [{'label': 'NON_TOXIC', 'score': 0.95}]
        ml_service.pipelines['intent'].return_value = {
            'labels': ['casual', 'support'], 'scores': [0.8, 0.2]
        }
        ml_service.pipelines['sentiment'].return_value = [{'label': 'POSITIVE', 'score': 0.7}]
        ml_service.pipelines['emotion'].return_value = [{'label': 'joy', 'score': 0.6}]
        
        text = "Hello, how are you today? I'm having a great day!"
        result = ml_service.analyze_text_comprehensive(text)
        
        assert result['risk_score'] < 0.3
        assert result['risk_level'] in ['minimal', 'low']
        assert result['toxicity']['is_toxic'] == False
        assert result['intent']['is_crisis'] == False

class TestMLServiceIntegration:
    """Integration tests for ML service"""
    
    def test_get_ml_service_singleton(self):
        """Test that get_ml_service returns singleton"""
        with patch('app.ml_models.AdvancedMLService') as mock_service:
            service1 = get_ml_service()
            service2 = get_ml_service()
            
            assert service1 is service2
    
    @pytest.mark.asyncio
    async def test_concurrent_analysis(self):
        """Test concurrent text analysis"""
        with patch('app.ml_models.pipeline') as mock_pipeline, \
             patch('app.ml_models.spacy.load') as mock_spacy:
            
            mock_pipeline.return_value = Mock()
            mock_spacy.return_value = Mock()
            
            service = AdvancedMLService()
            
            service.pipelines['toxicity'].return_value = [{'label': 'NON_TOXIC', 'score': 0.9}]
            service.pipelines['intent'].return_value = {
                'labels': ['casual'], 'scores': [0.8]
            }
            service.pipelines['sentiment'].return_value = [{'label': 'NEUTRAL', 'score': 0.6}]
            service.pipelines['emotion'].return_value = [{'label': 'neutral', 'score': 0.5}]
            
            texts = [
                "Hello world",
                "How are you?",
                "Nice weather today",
                "Thank you for your help"
            ]
            
            tasks = [
                asyncio.create_task(
                    asyncio.to_thread(service.analyze_text_comprehensive, text)
                ) for text in texts
            ]
            
            results = await asyncio.gather(*tasks)
            
            assert len(results) == 4
            for result in results:
                assert 'risk_score' in result
                assert 'risk_level' in result

if __name__ == "__main__":
    pytest.main([__file__])