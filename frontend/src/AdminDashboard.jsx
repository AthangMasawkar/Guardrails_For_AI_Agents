import React from 'react';
import { ClerkProvider, SignedIn, SignedOut, SignInButton, UserButton, useUser } from '@clerk/clerk-react';
import HumanModeration from './components/HumanModeration';
import 'bootstrap/dist/css/bootstrap.min.css';
import './AdminDashboard.css';

const PUBLISHABLE_KEY = import.meta.env.VITE_CLERK_PUBLISHABLE_KEY;

function AdminContent() {
  const { user } = useUser();

  // Check if user has admin/moderator role
  const isAdmin = user?.emailAddresses?.[0]?.emailAddress === '223127@theemcoe.org' || user?.publicMetadata?.role === 'moderator';

  return (
    <div className="admin-dashboard">
      <SignedOut>
        <div className="admin-auth-page">
          <div className="container">
            <div className="row justify-content-center">
              <div className="col-md-6">
                <div className="card shadow">
                  <div className="card-body text-center p-5">
                    <div className="mb-4">
                      <h1 className="display-4">🛡️</h1>
                      <h2>ByteChat Human Moderation Dashboard</h2>
                      <p className="text-muted">Moderation & Content Management</p>
                    </div>
                    <div className="alert alert-info">
                      <strong>Admin Access Required</strong><br/>
                      Please sign in with your administrator credentials
                    </div>
                    <SignInButton mode="modal" className="btn btn-primary btn-lg">
                      Sign In as Admin
                    </SignInButton>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </SignedOut>

      <SignedIn>
        {!isAdmin ? (
          <div className="access-denied">
            <div className="container">
              <div className="row justify-content-center">
                <div className="col-md-8">
                  <div className="card shadow border-danger">
                    <div className="card-body text-center p-5">
                      <div className="mb-4">
                        <h1 className="display-1 text-danger">🚫</h1>
                        <h2 className="text-danger">Access Denied</h2>
                        <p className="text-muted">You don't have permission to access the admin dashboard</p>
                      </div>
                      <div className="alert alert-danger">
                        <strong>Administrator privileges required</strong><br/>
                        Current user: {user?.emailAddresses?.[0]?.emailAddress}<br/>
                        Role: {user?.publicMetadata?.role || 'user'}
                      </div>
                      <div className="d-flex gap-3 justify-content-center">
                        <UserButton />
                        <a href="/" className="btn btn-outline-primary">
                          Go to Main App
                        </a>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="admin-interface">
            {/* Admin Header */}
            <nav className="navbar navbar-dark bg-dark shadow-sm">
              <div className="container-fluid">
                <div className="d-flex align-items-center">
                  <span className="navbar-brand mb-0 h1">
                    🛡️ ByteChat Human Moderation Dashboard
                  </span>
                  <span className="badge bg-success ms-2">
                    {user?.publicMetadata?.role || 'admin'}
                  </span>
                </div>
                <div className="d-flex align-items-center gap-3">
                  <span className="text-light small">
                    Welcome, {user?.firstName || user?.emailAddresses?.[0]?.emailAddress}
                  </span>
                  <a href="/" className="btn btn-outline-light btn-sm">
                    Main App
                  </a>
                  <UserButton />
                </div>
              </div>
            </nav>

            {/* Main Admin Content */}
            <div className="admin-content">
              <HumanModeration />
            </div>
          </div>
        )}
      </SignedIn>
    </div>
  );
}

function AdminDashboard() {
  return (
    <ClerkProvider publishableKey={PUBLISHABLE_KEY}>
      <AdminContent />
    </ClerkProvider>
  );
}

export default AdminDashboard;