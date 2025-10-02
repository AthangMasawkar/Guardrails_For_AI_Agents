import React, { useState, useEffect } from 'react';
import { useAuth } from '@clerk/clerk-react';
import conversationApi from '../api/conversationApi';
import './ConversationSidebar.css';

function ConversationSidebar({ 
  conversations, 
  currentConversationId, 
  onSelectConversation, 
  onNewConversation, 
  onDeleteConversation,
  onUpdateTitle,
  isLoading 
}) {
  const [editingId, setEditingId] = useState(null);
  const [editTitle, setEditTitle] = useState('');
  const { getToken } = useAuth();

  const handleEditTitle = (conversation) => {
    setEditingId(conversation.id);
    setEditTitle(conversation.title);
  };

  const handleSaveTitle = async (conversationId) => {
    try {
      const token = await getToken();
      await conversationApi.updateTitle(token, conversationId, editTitle);
      onUpdateTitle(conversationId, editTitle);
      setEditingId(null);
      setEditTitle('');
    } catch (error) {
      console.error('Failed to update title:', error);
    }
  };

  const handleDeleteConversation = async (conversationId, e) => {
    e.stopPropagation();
    if (window.confirm('Are you sure you want to delete this conversation?')) {
      try {
        const token = await getToken();
        await conversationApi.deleteConversation(token, conversationId);
        onDeleteConversation(conversationId);
      } catch (error) {
        console.error('Failed to delete conversation:', error);
      }
    }
  };

  const formatDate = (dateString) => {
    const date = new Date(dateString);
    const now = new Date();
    const diffTime = Math.abs(now - date);
    const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));
    
    if (diffDays === 1) return 'Today';
    if (diffDays === 2) return 'Yesterday';
    if (diffDays <= 7) return `${diffDays - 1} days ago`;
    return date.toLocaleDateString();
  };

  return (
    <div className="conversation-sidebar">
      <div className="sidebar-header">
        <button 
          className="new-chat-btn"
          onClick={onNewConversation}
          disabled={isLoading}
        >
          <span className="plus-icon">+</span>
          New Chat
        </button>
      </div>

      <div className="conversations-list">
        {isLoading ? (
          <div className="loading-conversations">
            <div className="loading-spinner"></div>
            <span>Loading conversations...</span>
          </div>
        ) : conversations.length === 0 ? (
          <div className="empty-state">
            <p>No conversations yet</p>
            <p>Start a new chat to begin!</p>
          </div>
        ) : (
          conversations.map((conversation) => (
            <div
              key={conversation.id}
              className={`conversation-item ${currentConversationId === conversation.id ? 'active' : ''}`}
              onClick={() => onSelectConversation(conversation.id)}
            >
              <div className="conversation-content">
                {editingId === conversation.id ? (
                  <input
                    type="text"
                    value={editTitle}
                    onChange={(e) => setEditTitle(e.target.value)}
                    onBlur={() => handleSaveTitle(conversation.id)}
                    onKeyPress={(e) => {
                      if (e.key === 'Enter') {
                        handleSaveTitle(conversation.id);
                      }
                    }}
                    className="title-edit-input"
                    autoFocus
                  />
                ) : (
                  <div className="conversation-title" title={conversation.title}>
                    {conversation.title}
                  </div>
                )}
                <div className="conversation-meta">
                  <span className="message-count">{conversation.message_count} messages</span>
                  <span className="conversation-date">{formatDate(conversation.updated_at)}</span>
                </div>
              </div>
              
              <div className="conversation-actions">
                <button
                  className="edit-btn"
                  onClick={(e) => {
                    e.stopPropagation();
                    handleEditTitle(conversation);
                  }}
                  title="Edit title"
                >
                  ✏️
                </button>
                <button
                  className="delete-btn"
                  onClick={(e) => handleDeleteConversation(conversation.id, e)}
                  title="Delete conversation"
                >
                  🗑️
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

export default ConversationSidebar;
