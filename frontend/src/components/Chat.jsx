import React, { useState } from 'react';
import { useAuth } from '@clerk/clerk-react';
import './Chat.css';

function Chat({ fullscreenMode, onToggleFullscreen }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [analysisResults, setAnalysisResults] = useState(null);
  const { getToken } = useAuth();

  const sendMessage = async () => {
    if (input.trim() && !isLoading) {
      const userMessage = { 
        text: input, 
        sender: 'user', 
        timestamp: new Date().toISOString(),
        id: Date.now()
      };
      
      setMessages(prev => [...prev, userMessage]);
      setIsLoading(true);
      
      try {
        const token = await getToken();
        
        const response = await fetch('http://localhost:8000/api/v1/filter/input', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`
          },
          body: JSON.stringify({
            text: input,
            session_id: `session_${Date.now()}`,
            context: {}
          })
        });

        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }

        const analysisData = await response.json();
        setAnalysisResults(analysisData);

        if (analysisData.action_taken === 'escalate_crisis') {
          const crisisMessage = {
            text: "I've detected that you might be going through a difficult time. Your safety is important. Please consider reaching out for help.",
            sender: 'system',
            timestamp: new Date().toISOString(),
            id: Date.now() + 1,
            type: 'crisis',
            resources: analysisData.crisis_resources
          };
          setMessages(prev => [...prev, crisisMessage]);
        } else if (analysisData.action_taken === 'escalate' || analysisData.action_taken === 'block') {
          const warningMessage = {
            text: "I've detected potentially harmful content in your message. Please be mindful of your language and consider rephrasing.",
            sender: 'system',
            timestamp: new Date().toISOString(),
            id: Date.now() + 1,
            type: 'warning',
            reasoning: analysisData.reasoning
          };
          setMessages(prev => [...prev, warningMessage]);
        } else if (analysisData.flagged_for_review) {
          const reviewMessage = {
            text: "Your message has been flagged for review by our moderation team. This is for safety purposes.",
            sender: 'system',
            timestamp: new Date().toISOString(),
            id: Date.now() + 1,
            type: 'review'
          };
          setMessages(prev => [...prev, reviewMessage]);
        } else {
          const aiMessage = {
            text: "I understand your message. How can I help you today?",
            sender: 'assistant',
            timestamp: new Date().toISOString(),
            id: Date.now() + 1,
            analysis: {
              risk_level: analysisData.risk_level,
              intent: analysisData.intent,
              safe: analysisData.safe_to_proceed
            }
          };
          setMessages(prev => [...prev, aiMessage]);
        }

      } catch (error) {
        console.error('Error sending message:', error);
        const errorMessage = {
          text: "I'm sorry, you're feeling this way. Please consider reaching out to a trusted friend, family member, or a mental health professional for support.",
          sender: 'system',
          timestamp: new Date().toISOString(),
          id: Date.now() + 1,
          type: 'error'
        };
        setMessages(prev => [...prev, errorMessage]);
      } finally {
        setIsLoading(false);
        setInput('');
      }
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const renderMessage = (message) => {
    const messageClass = `message ${message.sender} ${message.type || ''}`;
    
    return (
      <div key={message.id} className={messageClass}>
        <div className="message-content">
          {message.text}
          
          {/* Crisis resources */}
          {message.type === 'crisis' && message.resources && (
            <div className="crisis-resources">
              <h4>🆘 Crisis Support Resources:</h4>
              <ul>
                <li>📞 {message.resources.immediate_help}</li>
                <li>💬 {message.resources.text_support}</li>
                {message.resources.chat_support && (
                  <li>🌐 <a href={message.resources.chat_support} target="_blank" rel="noopener noreferrer">Online Chat Support</a></li>
                )}
              </ul>
              <p className="crisis-message">{message.resources.message}</p>
            </div>
          )}
          
          {/* Analysis info for assistant messages */}
          {message.sender === 'assistant' && message.analysis && (
            <div className="analysis-info">
              <small>
                Risk: {message.analysis.risk_level} | Intent: {message.analysis.intent} | 
                Safe: {message.analysis.safe ? 'Safe' : 'Risky'}
              </small>
            </div>
          )}
          
          {/* Warning reasoning */}
          {message.type === 'warning' && message.reasoning && (
            <div className="warning-reasoning">
              <small>Reason: {message.reasoning}</small>
            </div>
          )}
        </div>
        
        <div className="message-timestamp">
          {new Date(message.timestamp).toLocaleTimeString()}
        </div>
      </div>
    );
  };

  return (
    <div className={`chat-container ${fullscreenMode ? 'fullscreen' : ''}`}>
      {fullscreenMode && (
        <div className="fullscreen-header">
          <button className="exit-fullscreen-btn" onClick={onToggleFullscreen}>
            ✕ Exit Fullscreen
          </button>
        </div>
      )}
      
      {/* Analysis Results Panel */}
      {analysisResults && !fullscreenMode && (
        <div className="analysis-panel">
          <h4>Latest Analysis</h4>
          <div className="analysis-stats">
            <span className={`risk-badge ${analysisResults.risk_level}`}>
              Risk: {analysisResults.risk_level}
            </span>
            <span className="intent-badge">
              Intent: {analysisResults.intent}
            </span>
            <span className={`safety-badge ${analysisResults.safe_to_proceed ? 'safe' : 'unsafe'}`}>
              {analysisResults.safe_to_proceed ? '✅ Safe' : '⚠️ Flagged'}
            </span>
          </div>
          <div className="analysis-details">
            <small>
              Processing: {analysisResults.processing_time_ms?.toFixed(1)}ms | 
              Confidence: {(analysisResults.confidence * 100).toFixed(1)}%
            </small>
          </div>
        </div>
      )}
      
      <div className="messages-container">
        {messages.length === 0 ? (
          <div className="welcome-message">
            <p>Welcome to ByteChat! Start a conversation with our AI assistant.</p>
            <p style={{ fontSize: '0.9rem', marginTop: '10px', opacity: '0.6' }}>
              Your messages are analyzed for safety and appropriateness in real-time.
            </p>
            <div className="safety-features">
              <div className="feature">🛡️ Content Filtering</div>
              <div className="feature">🆘 Crisis Detection</div>
              <div className="feature">🔒 Privacy Protection</div>
            </div>
          </div>
        ) : (
          messages.map(renderMessage)
        )}
        
        {isLoading && (
          <div className="message assistant loading">
            <div className="message-content">
              <div className="typing-indicator">
                <span></span>
                <span></span>
                <span></span>
              </div>
              Analyzing your message...
            </div>
          </div>
        )}
      </div>

      <div className="input-container">
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyPress={handleKeyPress}
          placeholder="Type your message here... (Press Enter to send, Shift+Enter for new line)"
          className="message-input"
          rows="1"
          disabled={isLoading}
        />
        <button 
          onClick={sendMessage} 
          className="send-button" 
          disabled={!input.trim() || isLoading}
        >
          {isLoading ? '⏳' : 'Send'}
        </button>
      </div>
    </div>
  );
}

export default Chat;