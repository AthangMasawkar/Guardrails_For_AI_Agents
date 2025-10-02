const API_BASE_URL = 'http://localhost:8000/api/v1';

const getAuthToken = () => {
  return localStorage.getItem('clerk_token') || 'mock_admin_token_for_demo';
};

const apiRequest = async (endpoint, options = {}) => {
  const url = `${API_BASE_URL}${endpoint}`;
  const config = {
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${getAuthToken()}`,
      ...options.headers,
    },
    ...options,
  };

  try {
    const response = await fetch(url, config);
    
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || `HTTP error! status: ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    console.error('API request failed:', error);
    throw error;
  }
};

const transformCaseData = (apiFlag) => ({
  id: apiFlag.id,
  status: apiFlag.status === 'pending' ? 'Pending' : 
          apiFlag.status === 'resolved' ? 'Resolved' : 'Rejected',
  priority: apiFlag.severity === 'critical' ? 'P0' : 
           apiFlag.severity === 'high' ? 'P1' : 'P2',
  type: apiFlag.flag_type || 'Content Review',
  user: {
    id: apiFlag.user_id,
    email: apiFlag.user_email,
  },
  content: apiFlag.message_content,
  risk_score: apiFlag.risk_score,
  reason: apiFlag.reason,
  created_at: apiFlag.created_at,
  processing_time_ms: apiFlag.processing_time_ms,
  severity: apiFlag.severity
});

export const fetchCases = async (status = 'Pending', priority = '') => {
  try {
    const params = new URLSearchParams();
    
    if (status === 'Pending') {
      params.append('status', 'pending');
    } else if (status === 'Resolved') {
      params.append('status', 'resolved');
    }
    
    params.append('limit', '50');
    
    const endpoint = `/admin/moderation/flags?${params.toString()}`;
    const data = await apiRequest(endpoint);
    
    return data.map(transformCaseData);
    
  } catch (error) {
    console.error('Failed to fetch cases:', error);
    throw new Error(`Failed to load cases: ${error.message}`);
  }
};

export const fetchCaseDetail = async (caseId) => {
  try {
    const endpoint = `/admin/moderation/flags/${caseId}`;
    const data = await apiRequest(endpoint);
    
    return {
      id: data.id,
      status: data.flag.status === 'pending' ? 'Pending' : 
              data.flag.status === 'resolved' ? 'Resolved' : 'Rejected',
      priority: data.flag.severity === 'critical' ? 'P0' : 
               data.flag.severity === 'high' ? 'P1' : 'P2',
      type: data.flag.type || 'Content Review',
      user: {
        id: data.user.user_id,
        email: data.user.email,
        age: data.user.age,
        tier: data.user.tier,
        role: data.user.role
      },
      content: data.message.content,
      scrubbed_content: data.message.scrubbed_content,
      risk_score: data.message.risk_score,
      toxicity_score: data.message.toxicity_score,
      intent: data.message.intent,
      reason: data.flag.reason,
      created_at: data.flag.created_at,
      reviewed_by: data.flag.reviewed_by,
      reviewed_at: data.flag.reviewed_at,
      resolution_notes: data.flag.resolution_notes,
      processing_time_ms: data.message.processing_time_ms,
      action_taken: data.message.action_taken,
      severity: data.flag.severity
    };
    
  } catch (error) {
    console.error('Failed to fetch case detail:', error);
    throw new Error(`Failed to load case details: ${error.message}`);
  }
};

export const resolveCase = async (caseId, resolution, notes = '') => {
  try {
    const params = new URLSearchParams();
    params.append('resolution', resolution.toLowerCase());
    if (notes) {
      params.append('notes', notes);
    }
    
    const endpoint = `/admin/moderation/flags/${caseId}/resolve?${params.toString()}`;
    const data = await apiRequest(endpoint, {
      method: 'PUT'
    });
    
    return data;
    
  } catch (error) {
    console.error('Failed to resolve case:', error);
    throw new Error(`Failed to resolve case: ${error.message}`);
  }
};

export const fetchAnalytics = async () => {
  try {
    const endpoint = '/admin/analytics';
    const data = await apiRequest(endpoint);
    
    return {
      totalCases: data.total_flags,
      pendingCases: data.pending_flags,
      criticalCases: data.critical_flags,
      totalUsers: data.total_users,
      systemHealth: data.system_health,
      avgProcessingTime: data.average_processing_time_ms || 150
    };
    
  } catch (error) {
    console.error('Failed to fetch analytics:', error);
    throw new Error(`Failed to load analytics: ${error.message}`);
  }
};

export const testConnection = async () => {
  try {
    const data = await apiRequest('/health');
    return {
      connected: true,
      version: data.version,
      status: data.status,
      avgProcessingTime: data.average_processing_time_ms || 150
    };
  } catch (error) {
    return {
      connected: false,
      error: error.message
    };
  }
};