const API_BASE = '/api';

function getToken() { return localStorage.getItem('token'); }
function setToken(t) { localStorage.setItem('token', t); }
function clearToken() { localStorage.removeItem('token'); localStorage.removeItem('username'); localStorage.removeItem('role'); localStorage.removeItem('nickname'); }

async function request(path, options = {}) {
  const token = getToken();
  const headers = { ...options.headers };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (!(options.body instanceof FormData)) headers['Content-Type'] = 'application/json';

  const resp = await fetch(`${API_BASE}${path}`, { ...options, headers });

  const ct = resp.headers.get('content-type') || '';
  if (ct.includes('application/zip')) {
    if (!resp.ok) throw new Error('下载失败');
    return resp.blob();
  }

  const data = await resp.json();
  if (!resp.ok) throw new Error(data.detail || `请求失败 (${resp.status})`);
  return data;
}

export const api = {
  async login(username, password) {
    const data = await request('/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) });
    setToken(data.access_token);
    localStorage.setItem('username', data.username);
    localStorage.setItem('role', data.role);
    localStorage.setItem('nickname', data.nickname || data.username);
    return data;
  },
  async register(username, password, nickname) {
    const data = await request('/auth/register', { method: 'POST', body: JSON.stringify({ username, password, nickname: nickname || '' }) });
    setToken(data.access_token);
    localStorage.setItem('username', data.username);
    localStorage.setItem('role', data.role);
    localStorage.setItem('nickname', data.nickname || data.username);
    return data;
  },
  logout() { clearToken(); },
  getToken,
  isLoggedIn() { return !!getToken(); },
  getUsername() { return localStorage.getItem('username') || ''; },
  getNickname() { return localStorage.getItem('nickname') || localStorage.getItem('username') || ''; },
  getRole() { return localStorage.getItem('role') || ''; },

  async generateBatch({ mode, files, productFiles, referenceFiles, prompt, useDefaultPrompt, width, height, outputFormat }) {
    const fd = new FormData();
    fd.append('mode', mode);
    if (files?.length) files.forEach(f => fd.append('files', f));
    if (productFiles?.length) productFiles.forEach(f => fd.append('product_files', f));
    if (referenceFiles?.length) referenceFiles.forEach(f => fd.append('reference_files', f));
    fd.append('prompt', prompt || '');
    fd.append('use_default_prompt', useDefaultPrompt ? 'true' : 'false');
    fd.append('width', String(width || 1200));
    fd.append('height', String(height || 1600));
    fd.append('output_format', outputFormat || 'jpg');
    return request('/ai-image/generate-batch', { method: 'POST', body: fd });
  },

  // --- 批次管理 ---
  async getBatchStatus(batchId) { return request(`/batches/${batchId}`); },
  async getBatch(batchId) { return request(`/batches/${batchId}`); },
  async listBatches(limit = 20, offset = 0) { return request(`/batches?limit=${limit}&offset=${offset}`); },
  async createBatch(data) { return request('/batches', { method: 'POST', body: JSON.stringify(data) }); },

  // --- 任务管理 ---
  async getTask(taskId) { return request(`/tasks/${taskId}`); },
  async retryTask(taskId) { return request(`/tasks/${taskId}/retry`, { method: 'POST' }); },
  async reviewTask(taskId, status, notes = '') { return request(`/tasks/${taskId}/review`, { method: 'POST', body: JSON.stringify({ review_status: status, review_notes: notes }) }); },

  // --- 导出 ---
  async exportBatch(batchId) { return request(`/batches/${batchId}/export`, { method: 'POST' }); },
  async downloadExport(exportKey) { window.open(`/api/exports/${exportKey}/download`, '_blank'); },

  async retryFailed(batchId) { return request(`/ai-image/batches/${batchId}/retry-failed`, { method: 'POST' }); },

  async downloadZip(zipToken) {
    const fd = new FormData(); fd.append('zip_token', zipToken);
    const token = getToken();
    const resp = await fetch(`${API_BASE}/ai-image/download-zip`, {
      method: 'POST', headers: token ? { Authorization: `Bearer ${token}` } : {}, body: fd,
    });
    if (!resp.ok) { const d = await resp.json().catch(()=>({})); throw new Error(d.detail || '下载失败'); }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a'); a.href = url; a.download = `ai_generate_${Date.now()}.zip`;
    document.body.appendChild(a); a.click(); document.body.removeChild(a); URL.revokeObjectURL(url);
  },

  // --- 历史记录 ---
  async getMyHistory(limit = 50, offset = 0) { return request(`/user/history?limit=${limit}&offset=${offset}`); },
  async deleteHistoryItem(taskId) { return request(`/user/history/${taskId}`, { method: 'DELETE' }); },
};
