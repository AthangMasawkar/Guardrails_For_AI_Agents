import { ClerkProvider, SignedIn, SignedOut, SignInButton, UserButton, useUser } from '@clerk/clerk-react';
import { useState } from 'react';
import Chat from './components/Chat';
import ChatGPTInterface from './components/ChatGPTInterface';
import UserProfileSetup from './components/UserProfileSetup';
import './App.css';

const PUBLISHABLE_KEY = import.meta.env.VITE_CLERK_PUBLISHABLE_KEY;

function AppContent() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [fullscreenMode, setFullscreenMode] = useState(false);
  const [profileSetupComplete, setProfileSetupComplete] = useState(false);
  const { user } = useUser();

  const toggleSidebar = () => {
    setSidebarOpen(!sidebarOpen);
  };

  const toggleCollapse = () => {
    setSidebarCollapsed(!sidebarCollapsed);
  };

  const closeSidebar = () => {
    setSidebarOpen(false);
  };

  const toggleFullscreen = () => {
    setFullscreenMode(!fullscreenMode);
  };

  return (
    <div className="app">
      <div className="app-container">
        <SignedOut>
          <div className="auth-page">
            <h1>Welcome to ByteChat</h1>
            <p>Sign in to start your conversation</p>
            <SignInButton mode="modal" />
          </div>
        </SignedOut>

        <SignedIn>
        {!profileSetupComplete && (
          <UserProfileSetup onComplete={() => setProfileSetupComplete(true)} />
        )}
        
        {/* Sidebar */}
        {profileSetupComplete && !fullscreenMode && (
          <>
            <aside className={`sidebar ${sidebarCollapsed ? 'collapsed' : ''} ${sidebarOpen ? 'open' : ''}`}>
              <div className="sidebar-header">
                <h2>ByteChat</h2>
              </div>
              <div className="sidebar-content">
                <div className="sidebar-item active">
                  💬 Chat
                </div>
                {user && (
                  <div style={{ marginTop: 'auto', paddingTop: '20px', borderTop: '1px solid rgba(255, 255, 255, 0.1)' }}>
                    <div className="sidebar-item">
                      👤 {user.firstName || 'User'}
                    </div>
                  </div>
                )}
              </div>
            </aside>

            {/* Mobile overlay */}
            <div className={`overlay ${sidebarOpen ? 'show' : ''}`} onClick={closeSidebar}></div>
          </>
        )}

        {/* Main content */}
        {profileSetupComplete && (
        <div className={`main-content ${sidebarCollapsed ? 'sidebar-collapsed' : ''} ${fullscreenMode ? 'fullscreen' : ''}`}>
          {!fullscreenMode && (
            <header className="app-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                <button className="menu-toggle" onClick={toggleSidebar}>
                  ☰
                </button>
                <button className="menu-toggle" onClick={toggleCollapse} style={{ fontSize: '1.2rem' }}>
                  {sidebarCollapsed ? '▶' : '◀'}
                </button>
                <h1>ByteChat</h1>
              </div>
              <div className="user-controls">
                <button className="fullscreen-toggle" onClick={toggleFullscreen}>
                  ⛶
                </button>
                <UserButton />
              </div>
            </header>
          )}

          <main className={`app-main ${fullscreenMode ? 'fullscreen' : ''}`}>
            <ChatGPTInterface />
          </main>
        </div>
        )}
      </SignedIn>
      </div>
    </div>
  );
}

function App() {
  return (
    <ClerkProvider publishableKey={PUBLISHABLE_KEY}>
      <AppContent />
    </ClerkProvider>
  );
}

export default App;