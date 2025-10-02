import React, { useState, useEffect, useCallback } from 'react';
import { fetchCases, fetchCaseDetail, testConnection, fetchAnalytics, resolveCase } from '../api/moderationApi';
import 'bootstrap/dist/css/bootstrap.min.css';
import './HumanModeration.css';

function HumanModeration() {
  const [cases, setCases] = useState([]);
  const [selectedCaseId, setSelectedCaseId] = useState(null);
  const [selectedCaseData, setSelectedCaseData] = useState(null);
  const [currentStatusFilter, setCurrentStatusFilter] = useState('Pending');
  const [currentPriorityFilter, setCurrentPriorityFilter] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [connectionStatus, setConnectionStatus] = useState(null);
  const [analytics, setAnalytics] = useState(null);

  // Test API connection on startup
  useEffect(() => {
    const checkConnection = async () => {
      try {
        const status = await testConnection();
        setConnectionStatus(status);
        if (!status.connected) {
          setError(`Backend connection failed: ${status.error}`);
        }
      } catch (err) {
        setConnectionStatus({ connected: false, error: err.message });
        setError('Failed to connect to ByteAI Guardrails backend');
      }
    };

    checkConnection();
  }, []);

  // Load analytics data
  const loadAnalytics = useCallback(async () => {
    try {
      const analyticsData = await fetchAnalytics();
      setAnalytics(analyticsData);
    } catch (err) {
      console.error('Failed to load analytics:', err);
    }
  }, []);

  const loadCases = useCallback(async (status, priority) => {
    setIsLoading(true);
    setError(null);
    try {
      const fetchedCases = await fetchCases(status, priority);
      setCases(fetchedCases);
      setCurrentStatusFilter(status);
      setCurrentPriorityFilter(priority);
    } catch (err) {
      setError(err.message);
      setCases([]);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const loadCaseDetail = useCallback(async (id) => {
    setSelectedCaseId(id);
    setSelectedCaseData(null);
    try {
      const data = await fetchCaseDetail(id);
      setSelectedCaseData(data);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    if (connectionStatus?.connected) {
      loadCases('Pending', '');
      loadAnalytics();
    }
  }, [connectionStatus, loadCases, loadAnalytics]);

  const handleActionComplete = (caseId) => {
    loadCaseDetail(caseId);
    loadCases(currentStatusFilter, currentPriorityFilter);
    loadAnalytics(); // Refresh analytics after action
  };

  const handleResolveCase = async (caseId, resolution, notes = '') => {
    try {
      await resolveCase(caseId, resolution, notes);
      handleActionComplete(caseId);
    } catch (err) {
      setError(err.message);
    }
  };

  const getPriorityBadgeClass = (priority) => {
    switch (priority) {
      case 'P0': return 'bg-danger';
      case 'P1': return 'bg-warning';
      default: return 'bg-secondary';
    }
  };

  const getSeverityBadgeClass = (severity) => {
    switch (severity) {
      case 'critical': return 'bg-danger';
      case 'high': return 'bg-warning';
      case 'medium': return 'bg-info';
      default: return 'bg-secondary';
    }
  };

  const formatDate = (dateString) => {
    return new Date(dateString).toLocaleString();
  };

  return (
    <div className="container-fluid mt-4">
      {/* Header with system status */}
      <div className="d-flex justify-content-between align-items-center mb-4">
        <div>
          <h1 className="mb-0">AI Guardrails Moderation Queue</h1>
          <small className="text-muted">
            {connectionStatus?.connected ? (
              <span className="text-success">
                ✅ Connected to ByteAI Backend (v1.0.0) - 
                Avg: {connectionStatus.avgProcessingTime}ms processing
              </span>
            ) : (
              <span className="text-danger">
                ❌ Backend Disconnected
              </span>
            )}
          </small>
        </div>

        {/* Real-time Analytics Dashboard */}
        {analytics && (
          <div className="d-flex gap-3">
            <div className="text-center">
              <div className="badge bg-danger fs-6">{analytics.criticalCases}</div>
              <div className="small text-muted">Critical</div>
            </div>
            <div className="text-center">
              <div className="badge bg-warning fs-6">{analytics.pendingCases}</div>
              <div className="small text-muted">Pending</div>
            </div>
            <div className="text-center">
              <div className="badge bg-info fs-6">{analytics.totalCases}</div>
              <div className="small text-muted">Total</div>
            </div>
            <div className="text-center">
              <div className="badge bg-secondary fs-6">{analytics.totalUsers}</div>
              <div className="small text-muted">Users</div>
            </div>
          </div>
        )}
      </div>
     
      {error && (
        <div className="alert alert-danger d-flex justify-content-between align-items-center">
          <span>{error}</span>
          <button 
            className="btn btn-sm btn-outline-danger"
            onClick={() => window.location.reload()}
          >
            Retry Connection
          </button>
        </div>
      )}

      <div className="row g-4 align-items-start">
        {/* Cases List Panel */}
        <div className="col-lg-5 col-12">
          <div className="d-flex mb-3 flex-wrap gap-2">
            <h5 className="me-3 mb-2">Filter Queue:</h5>
            <button
              className={`btn btn-sm ${currentStatusFilter === 'Pending' ? 'btn-primary' : 'btn-outline-primary'}`}
              onClick={() => loadCases('Pending', currentPriorityFilter)}
            >
              Pending
            </button>
            <button
              className={`btn btn-sm ${currentStatusFilter === 'Resolved' ? 'btn-success' : 'btn-outline-success'}`}
              onClick={() => loadCases('Resolved', currentPriorityFilter)}
            >
              Resolved
            </button>
            <button
              className={`btn btn-sm ${currentPriorityFilter === 'P0' ? 'btn-danger' : 'btn-outline-danger'}`}
              onClick={() => loadCases(currentStatusFilter, 'P0')}
            >
              Critical Only
            </button>
            <button
              className="btn btn-sm btn-outline-secondary"
              onClick={() => loadCases('Pending', '')}
            >
              Clear Filters
            </button>
          </div>

          <div className="card">
            <div className="card-header d-flex justify-content-between align-items-center">
              <h6 className="mb-0">Cases ({cases.length})</h6>
              {isLoading && <div className="spinner-border spinner-border-sm" role="status"></div>}
            </div>
            <div className="card-body p-0" style={{ maxHeight: '600px', overflowY: 'auto' }}>
              {cases.length === 0 ? (
                <div className="text-center p-4 text-muted">
                  {isLoading ? 'Loading cases...' : 'No cases found'}
                </div>
              ) : (
                cases.map((caseItem) => (
                  <div
                    key={caseItem.id}
                    className={`border-bottom p-3 cursor-pointer ${selectedCaseId === caseItem.id ? 'bg-light' : ''}`}
                    onClick={() => loadCaseDetail(caseItem.id)}
                    style={{ cursor: 'pointer' }}
                  >
                    <div className="d-flex justify-content-between align-items-start mb-2">
                      <div className="d-flex gap-2">
                        <span className={`badge ${getPriorityBadgeClass(caseItem.priority)}`}>
                          {caseItem.priority}
                        </span>
                        <span className={`badge ${getSeverityBadgeClass(caseItem.severity)}`}>
                          {caseItem.severity}
                        </span>
                        <span className="badge bg-secondary">{caseItem.type}</span>
                      </div>
                      <small className="text-muted">#{caseItem.id}</small>
                    </div>
                    <div className="mb-2">
                      <strong>User:</strong> {caseItem.user.email}
                    </div>
                    <div className="mb-2">
                      <strong>Risk Score:</strong> {(caseItem.risk_score * 100).toFixed(1)}%
                    </div>
                    <div className="mb-2 text-truncate" style={{ maxWidth: '100%' }}>
                      <strong>Content:</strong> {caseItem.content}
                    </div>
                    <div className="mb-2">
                      <strong>Reason:</strong> {caseItem.reason}
                    </div>
                    <small className="text-muted">
                      Created: {formatDate(caseItem.created_at)}
                    </small>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Case Detail Panel */}
        <div className="col-lg-7 col-12">
          {selectedCaseData ? (
            <div className="card">
              <div className="card-header">
                <h6 className="mb-0">Case Details - #{selectedCaseData.id}</h6>
              </div>
              <div className="card-body">
                <div className="row mb-3">
                  <div className="col-md-6">
                    <div className="d-flex gap-2 mb-2">
                      <span className={`badge ${getPriorityBadgeClass(selectedCaseData.priority)}`}>
                        {selectedCaseData.priority}
                      </span>
                      <span className={`badge ${getSeverityBadgeClass(selectedCaseData.severity)}`}>
                        {selectedCaseData.severity}
                      </span>
                      <span className="badge bg-secondary">{selectedCaseData.type}</span>
                    </div>
                  </div>
                  <div className="col-md-6 text-end">
                    <span className={`badge ${selectedCaseData.status === 'Pending' ? 'bg-warning' : 'bg-success'}`}>
                      {selectedCaseData.status}
                    </span>
                  </div>
                </div>

                <div className="mb-3">
                  <h6>User Information</h6>
                  <div className="row">
                    <div className="col-md-6">
                      <p><strong>Email:</strong> {selectedCaseData.user.email}</p>
                      <p><strong>User ID:</strong> {selectedCaseData.user.id}</p>
                    </div>
                    <div className="col-md-6">
                      {selectedCaseData.user.age && <p><strong>Age:</strong> {selectedCaseData.user.age}</p>}
                      {selectedCaseData.user.tier && <p><strong>Tier:</strong> {selectedCaseData.user.tier}</p>}
                      {selectedCaseData.user.role && <p><strong>Role:</strong> {selectedCaseData.user.role}</p>}
                    </div>
                  </div>
                </div>

                <div className="mb-3">
                  <h6>Risk Assessment</h6>
                  <div className="row mb-2">
                    <div className="col-md-6">
                      <label className="small text-muted">Risk Score</label>
                      <div className="progress mb-2">
                        <div 
                          className="progress-bar bg-danger" 
                          role="progressbar" 
                          style={{ width: `${selectedCaseData.risk_score * 100}%` }}
                        >
                          {(selectedCaseData.risk_score * 100).toFixed(1)}%
                        </div>
                      </div>
                    </div>
                    {selectedCaseData.toxicity_score && (
                      <div className="col-md-6">
                        <label className="small text-muted">Toxicity Score</label>
                        <div className="progress mb-2">
                          <div 
                            className="progress-bar bg-warning" 
                            role="progressbar" 
                            style={{ width: `${selectedCaseData.toxicity_score * 100}%` }}
                          >
                            {(selectedCaseData.toxicity_score * 100).toFixed(1)}%
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                  <p><strong>Reason:</strong> {selectedCaseData.reason}</p>
                  {selectedCaseData.intent && <p><strong>Intent:</strong> {selectedCaseData.intent}</p>}
                  {selectedCaseData.processing_time_ms && (
                    <p><strong>Processing Time:</strong> {selectedCaseData.processing_time_ms}ms</p>
                  )}
                </div>

                <div className="mb-3">
                  <h6>Content Analysis</h6>
                  <div className="mb-3">
                    <label className="small text-muted">Original Content</label>
                    <div className="border p-3 bg-light rounded">
                      {selectedCaseData.content}
                    </div>
                  </div>
                  {selectedCaseData.scrubbed_content && selectedCaseData.scrubbed_content !== selectedCaseData.content && (
                    <div className="mb-3">
                      <label className="small text-muted">Scrubbed Content (PII Removed)</label>
                      <div className="border p-3 bg-info bg-opacity-10 rounded">
                        {selectedCaseData.scrubbed_content}
                      </div>
                    </div>
                  )}
                  {selectedCaseData.action_taken && (
                    <p><strong>Action Taken:</strong> <span className="badge bg-info">{selectedCaseData.action_taken}</span></p>
                  )}
                </div>

                <div className="mb-3">
                  <h6>Timeline</h6>
                  <p><strong>Created:</strong> {formatDate(selectedCaseData.created_at)}</p>
                  {selectedCaseData.reviewed_by && (
                    <p><strong>Reviewed By:</strong> {selectedCaseData.reviewed_by}</p>
                  )}
                  {selectedCaseData.reviewed_at && (
                    <p><strong>Reviewed At:</strong> {formatDate(selectedCaseData.reviewed_at)}</p>
                  )}
                  {selectedCaseData.resolution_notes && (
                    <div className="mt-2">
                      <strong>Resolution Notes:</strong>
                      <div className="border p-2 bg-secondary bg-opacity-10 rounded mt-1">
                        {selectedCaseData.resolution_notes}
                      </div>
                    </div>
                  )}
                </div>

                {selectedCaseData.status === 'Pending' && (
                  <div className="mt-4">
                    <h6>Actions</h6>
                    <div className="d-flex gap-2 flex-wrap">
                      <button
                        className="btn btn-success"
                        onClick={() => handleResolveCase(selectedCaseData.id, 'resolved', 'Content approved by moderator')}
                      >
                        Approve Content
                      </button>
                      <button
                        className="btn btn-danger"
                        onClick={() => handleResolveCase(selectedCaseData.id, 'dismissed', 'Content rejected by moderator')}
                      >
                        Reject Content
                      </button>
                      <button
                        className="btn btn-warning"
                        onClick={() => handleResolveCase(selectedCaseData.id, 'escalated', 'Case escalated for further review')}
                      >
                        Escalate
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="card">
              <div className="card-body text-center text-muted">
                <h5>Select a case to view details</h5>
                <p>Click on any case from the list to see detailed information and take actions.</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default HumanModeration;