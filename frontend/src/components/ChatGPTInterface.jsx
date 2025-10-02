import React, { useState, useEffect, useRef } from 'react';
import { useAuth } from '@clerk/clerk-react';
import ConversationSidebar from './ConversationSidebar';
import conversationApi from '../api/conversationApi';
import './ChatGPTInterface.css';

function ChatGPTInterface() {
  const [conversations, setConversations] = useState([]);
  const [currentConversationId, setCurrentConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [inputText, setInputText] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isLoadingConversations, setIsLoadingConversations] = useState(true);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const messagesEndRef = useRef(null);
  const { getToken } = useAuth();

  // Scroll to bottom when new messages arrive
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  // Load conversations on component mount
  useEffect(() => {
    loadConversations();
  }, []);

  // Load messages when conversation changes
  useEffect(() => {
    if (currentConversationId) {
      loadMessages(currentConversationId);
    } else {
      setMessages([]);
    }
  }, [currentConversationId]);

  const loadConversations = async () => {
    try {
      setIsLoadingConversations(true);
      const token = await getToken();
      const data = await conversationApi.getConversations(token);
      setConversations(data);
    } catch (error) {
      console.error('Failed to load conversations:', error);
    } finally {
      setIsLoadingConversations(false);
    }
  };

  const loadMessages = async (conversationId) => {
    try {
      const token = await getToken();
      const data = await conversationApi.getMessages(token, conversationId);
      setMessages(data);
    } catch (error) {
      console.error('Failed to load messages:', error);
    }
  };

  const createNewConversation = async () => {
    try {
      const token = await getToken();
      const newConversation = await conversationApi.createConversation(token);
      setConversations(prev => [newConversation, ...prev]);
      setCurrentConversationId(newConversation.id);
      setMessages([]);
    } catch (error) {
      console.error('Failed to create conversation:', error);
    }
  };

  const selectConversation = (conversationId) => {
    setCurrentConversationId(conversationId);
    setSidebarOpen(false); // Close sidebar on mobile
  };

  const deleteConversation = async (conversationId) => {
    try {
      const token = await getToken();
      await conversationApi.deleteConversation(token, conversationId);
      setConversations(prev => prev.filter(conv => conv.id !== conversationId));
      if (currentConversationId === conversationId) {
        setCurrentConversationId(null);
        setMessages([]);
      }
    } catch (error) {
      console.error('Failed to delete conversation:', error);
    }
  };

  const updateConversationTitle = async (conversationId, newTitle) => {
    try {
      const token = await getToken();
      await conversationApi.updateTitle(token, conversationId, newTitle);
      setConversations(prev => 
        prev.map(conv => 
          conv.id === conversationId ? { ...conv, title: newTitle } : conv
        )
      );
    } catch (error) {
      console.error('Failed to update title:', error);
    }
  };

  const sendMessage = async () => {
    if (!inputText.trim() || !currentConversationId || isLoading) return;

    const userMessage = {
      id: Date.now(),
      content: inputText,
      sender: 'user',
      created_at: new Date().toISOString()
    };

    setMessages(prev => [...prev, userMessage]);
    setInputText('');
    setIsLoading(true);

    try {
      const token = await getToken();
      const data = await conversationApi.sendMessage(token, currentConversationId, userMessage.content);
      
      const aiMessage = {
        id: Date.now() + 1,
        content: data.message,
        sender: 'assistant',
        created_at: new Date().toISOString(),
        analysis: data.analysis
      };
      
      setMessages(prev => [...prev, aiMessage]);
      
      // Update conversation in the list
      setConversations(prev => 
        prev.map(conv => 
          conv.id === currentConversationId 
            ? { ...conv, message_count: conv.message_count + 2, updated_at: new Date().toISOString() }
            : conv
        )
      );
    } catch (error) {
      console.error('Failed to send message:', error);
      // Add error message
      const errorMessage = {
        id: Date.now() + 1,
        content: "Sorry, I encountered an error. Please try again.",
        sender: 'assistant',
        created_at: new Date().toISOString(),
        isError: true
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const formatTime = (dateString) => {
    return new Date(dateString).toLocaleTimeString([], { 
      hour: '2-digit', 
      minute: '2-digit' 
    });
  };

  return (
    <div className="chatgpt-interface">
      {/* Sidebar */}
      <div className={`sidebar-container ${sidebarOpen ? 'open' : 'closed'}`}>
        <ConversationSidebar
          conversations={conversations}
          currentConversationId={currentConversationId}
          onSelectConversation={selectConversation}
          onNewConversation={createNewConversation}
          onDeleteConversation={deleteConversation}
          onUpdateTitle={updateConversationTitle}
          isLoading={isLoadingConversations}
        />
      </div>

      {/* Main Chat Area */}
      <div className="chat-container">
        {/* Header */}
        <div className="chat-header">
          <button 
            className="sidebar-toggle"
            onClick={() => setSidebarOpen(!sidebarOpen)}
          >
            ☰
          </button>
          <h1>ByteChat</h1>
          <div className="header-actions">
            {currentConversationId && (
              <button 
                className="new-chat-header-btn"
                onClick={createNewConversation}
                title="New Chat"
              >
                +
              </button>
            )}
          </div>
        </div>

        {/* Messages Area */}
        <div className="messages-container">
          {messages.length === 0 ? (
            <div className="welcome-screen">
              <h2>Welcome to ByteChat</h2>
              <p>Start a new conversation or select an existing one from the sidebar.</p>
              <button 
                className="start-chat-btn"
                onClick={createNewConversation}
              >
                Start New Chat
              </button>
            </div>
          ) : (
            <div className="messages-list">
              {messages.map((message) => (
                <div 
                  key={message.id} 
                  className={`message ${message.sender} ${message.isError ? 'error' : ''}`}
                >
                  <div className="message-content">
                    <div className="message-text">
                      {message.content}
                    </div>
                    <div className="message-time">
                      {formatTime(message.created_at)}
                    </div>
                  </div>
                  {message.analysis && message.sender === 'assistant' && (
                    <div className="message-analysis">
                      <small>
                        Risk Score: {message.analysis.risk_score?.toFixed(2) || 'N/A'} | 
                        Action: {message.analysis.action_taken || 'N/A'}
                      </small>
                    </div>
                  )}
                </div>
              ))}
              {isLoading && (
                <div className="message assistant">
                  <div className="message-content">
                    <div className="typing-indicator">
                      <span></span>
                      <span></span>
                      <span></span>
                    </div>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Input Area */}
        <div className="input-container">
          <div className="input-wrapper">
            <textarea
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyPress={handleKeyPress}
              placeholder="Type your message here..."
              className="message-input"
              rows="1"
              disabled={!currentConversationId || isLoading}
            />
            <button
              onClick={sendMessage}
              disabled={!inputText.trim() || !currentConversationId || isLoading}
              className="send-button"
            >
              {isLoading ? '⏳' : '➤'}
            </button>
          </div>
        </div>
      </div>

      {/* Mobile Overlay */}
      {sidebarOpen && (
        <div 
          className="mobile-overlay"
          onClick={() => setSidebarOpen(false)}
        />
      )}
    </div>
  );
}

export default ChatGPTInterface;
