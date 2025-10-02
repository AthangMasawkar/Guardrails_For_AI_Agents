import React, { useState, useEffect } from 'react';
import { useAuth, useUser } from '@clerk/clerk-react';
import './UserProfileSetup.css';

function UserProfileSetup({ onComplete }) {
  const [age, setAge] = useState('');
  const [tier, setTier] = useState('free');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const [userProfile, setUserProfile] = useState(null);
  const { getToken } = useAuth();
  const { user } = useUser();

  useEffect(() => {
    fetchUserProfile();
  }, []);

  const fetchUserProfile = async () => {
    try {
      const token = await getToken();
      const response = await fetch('http://localhost:8000/api/v1/user/profile', {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      });

      if (response.ok) {
        const profile = await response.json();
        setUserProfile(profile);
        if (profile.age) {
          setAge(profile.age.toString());
        }
        if (profile.tier) {
          setTier(profile.tier);
        }
        // If profile is complete, auto-complete setup
        if (profile.age && profile.tier) {
          onComplete();
        }
      }
    } catch (error) {
      console.error('Error fetching user profile:', error);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsLoading(true);
    setError('');

    try {
      const token = await getToken();
      const response = await fetch('http://localhost:8000/api/v1/user/profile', {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          age: parseInt(age),
          tier: tier
        })
      });

      if (response.ok) {
        onComplete();
      } else {
        const errorData = await response.json();
        setError(errorData.detail || 'Failed to update profile');
      }
    } catch (error) {
      setError('Network error. Please try again.');
      console.error('Error updating profile:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const isFormValid = age && parseInt(age) >= 13 && parseInt(age) <= 120;

  return (
    <div className="profile-setup-overlay">
      <div className="profile-setup-modal">
        <div className="profile-setup-header">
          <h2>Complete Your Profile</h2>
          <p>Help us provide you with a safer, personalized experience</p>
        </div>

        <form onSubmit={handleSubmit} className="profile-setup-form">
          <div className="form-group">
            <label htmlFor="age">Age *</label>
            <input
              type="number"
              id="age"
              value={age}
              onChange={(e) => setAge(e.target.value)}
              min="13"
              max="120"
              required
              placeholder="Enter your age"
              className="form-input"
            />
            <small className="form-help">
              We use age to provide appropriate content filtering and safety measures
            </small>
          </div>

          <div className="form-group">
            <label htmlFor="tier">Subscription Tier</label>
            <select
              id="tier"
              value={tier}
              onChange={(e) => setTier(e.target.value)}
              className="form-select"
            >
              <option value="free">Free Tier</option>
              <option value="premium">Premium Tier</option>
            </select>
            <small className="form-help">
              Premium users get enhanced features and priority support
            </small>
          </div>

          {error && (
            <div className="error-message">
              {error}
            </div>
          )}

          <div className="form-actions">
            <button
              type="submit"
              disabled={!isFormValid || isLoading}
              className="submit-button"
            >
              {isLoading ? 'Saving...' : 'Complete Setup'}
            </button>
          </div>
        </form>

        <div className="safety-notice">
          <h4>🛡️ Your Safety Matters</h4>
          <p>
            ByteChat uses advanced AI to detect harmful content, crisis situations, 
            and inappropriate material. Your conversations are analyzed in real-time 
            to ensure a safe environment for everyone.
          </p>
          <div className="safety-features">
            <div className="safety-feature">
              <span className="feature-icon">🔍</span>
              <span>Content Analysis</span>
            </div>
            <div className="safety-feature">
              <span className="feature-icon">🆘</span>
              <span>Crisis Detection</span>
            </div>
            <div className="safety-feature">
              <span className="feature-icon">🔒</span>
              <span>Privacy Protection</span>
            </div>
            <div className="safety-feature">
              <span className="feature-icon">👥</span>
              <span>Human Moderation</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default UserProfileSetup;