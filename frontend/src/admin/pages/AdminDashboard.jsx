import { useState, useEffect, useCallback } from 'react';
import { api } from '../../api';

const TABS = [
  { key: 'dashboard', label: '仪表盘', icon: '📊' },
  { key: 'batches', label: '批次管理', icon: '📦' },
  { key: 'review', label: '审核质检', icon: '✅' },
  { key: 'settings', label: '系统设置', icon: '⚙️' },
];

export default function AdminDashboard({ onLogout }) {
  const [tab, setTab] = useState('dashboard');
  const [lockOpen, setLockOpen] = useState(false);
  const [lockReason, setLockReason] = useState('系统维护中，请稍候...');

  const handleLock = async () => {
    if (!lockReason.trim()) {
      alert('请输入关闭原因');
      return;
    }
    if (!confirm('确定要关闭用户端网站吗？用户将无法访问。')) return;
    try {
      const fd = new FormData();
      fd.append('reason', lockReason);
      const t = api.getToken();
      await fetch('/api/system/lock', { method: 'POST', headers: t ? { Authorization: `Bearer ${t}` } : {}, body: fd });
      alert('用户端网站已关闭');
      setLockOpen(false);
    } catch (e) { alert('关闭失败: ' + (e.message || '')); }
  };

  const handleUnlock = async () => {
    if (!confirm('确定要开启用户端网站吗？')) return;
    try {
      const t = api.getToken();
      await fetch('/api/system/unlock', { method: 'POST', headers: t ? { Authorization: `Bearer ${t}` } : {} });
      alert('用户端网站已开启');
    } catch (e) { alert('开启失败: ' + (e.message || '')); }
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <h3>🎨 AI 服装工作室</h3>
          <div className="version">管理控制台 v0.3.0</div>
          <div className="role-badge">{api.getRole() === 'admin' ? '👑 管理员' : '⚙️ 操作员'}</div>
        </div>
        <nav className="sidebar-nav">
          {TABS.map(t => (
            <a key={t.key} href="#" className={tab === t.key ? 'active' : ''}
              onClick={e => { e.preventDefault(); setTab(t.key); }}>
              <span className="nav-icon">{t.icon}</span>
              <span className="nav-label">{t.label}</span>
            </a>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div className="sidebar-user">
            <div className="sidebar-avatar">{api.getUsername()?.[0]?.toUpperCase()}</div>
            <div className="sidebar-user-info">
              <div className="name">{api.getUsername()}</div>
              <div className="role">{api.getRole() === 'admin' ? '管理员' : '操作员'}</div>
            </div>
            <button className="btn btn-ghost btn-sm" onClick={onLogout}>退出</button>
          </div>
        </div>
      </aside>

      <div className="main-area">
        <div className="topbar">
          <div className="topbar-left">
            <h2>{TABS.find(t => t.key === tab)?.icon} {TABS.find(t => t.key === tab)?.label}</h2>
          </div>
          <div className="topbar-right">
            {api.getRole() === 'admin' && (
              <button className="btn-emergency" onClick={() => setLockOpen(true)}>
                🚨 紧急控制
              </button>
            )}
            <a href="/" className="btn-admin-outline" style={{ textDecoration: 'none' }}>🏠 用户端</a>
          </div>
        </div>
        <div className="content" style={{ maxWidth: '100%' }}>
          {tab === 'dashboard' && <DashboardPanel />}
          {tab === 'batches' && <BatchPanel />}
          {tab === 'review' && <ReviewPanel />}
          {tab === 'settings' && <SettingsPanel />}
        </div>
      </div>

      {lockOpen && (
        <div className="modal-overlay" onClick={() => setLockOpen(false)}>
          <div className="emergency-modal" onClick={e => e.stopPropagation()}>
            <div className="emergency-header">
              <h3>🚨 紧急控制面板</h3>
              <button className="modal-close" onClick={() => setLockOpen(false)}>✕</button>
            </div>
            <div className="emergency-body">
              <div className="emergency-section">
                <label className="emergency-label">关闭原因</label>
                <textarea
                  className="emergency-textarea"
                  value={lockReason}
                  onChange={e => setLockReason(e.target.value)}
                  placeholder="请输入关闭用户端网站的原因，用户将看到此消息..."
                  rows={3}
                />
              </div>
              <div className="emergency-actions">
                <button className="btn-emergency-lock" onClick={handleLock}>
                  🔒 关闭用户端网站
                </button>
                <button className="btn-emergency-unlock" onClick={handleUnlock}>
                  🔓 开启用户端网站
                </button>
              </div>
              <div className="emergency-note">
                ⚠️ 关闭后，用户端将无法访问，所有正在进行的操作将被中断
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function DashboardPanel() {
  const [data, setData] = useState(null);
  const [health, setHealth] = useState(null);

  const load = useCallback(() => {
    const t = api.getToken();
    fetch('/api/admin/stats', { headers: t ? { Authorization: `Bearer ${t}` } : {} })
      .then(r => r.json()).then(setData).catch(() => {});
    fetch('/api/system/health', { headers: t ? { Authorization: `Bearer ${t}` } : {} })
      .then(r => r.json()).then(setHealth).catch(() => {});
  }, []);

  useEffect(() => {
    load();
    const interval = setInterval(load, 10000);
    return () => clearInterval(interval);
  }, [load]);

  if (!data) return <div style={{ textAlign: 'center', padding: 60 }}><div className="spinner"></div></div>;

  const h = health?.checks || {};
  const hOk = (k) => h[k] === 'ok';

  return (
    <div>
      <div className="admin-stat-grid">
        <StatCard label="总任务" value={data.tasks?.total || 0} color="#d4a574" />
        <StatCard label="成功" value={data.tasks?.success || 0} color="#10b981" />
        <StatCard label="失败" value={data.tasks?.failed || 0} color="#b91c1c" />
        <StatCard label="处理中" value={data.tasks?.processing || 0} color="#d4a574" />
        <StatCard label="成功率" value={(data.success_rate || 0) + '%'} color="#0d6b3d" />
        <StatCard label="总批次" value={data.batches?.total || 0} color="#b8860b" />
      </div>

      <div className="card" style={{ marginBottom: 20 }}>
        <h3 style={{ marginBottom: 16, fontSize:15, fontWeight:700 }}>系统健康状态</h3>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          {['database', 'celery', 'minio', 'comfyui'].map(k => (
            <span key={k} style={{
              padding: '8px 16px', borderRadius: 20, fontSize: 13, fontWeight: 600,
              background: hOk(k) ? '#ecfdf5' : '#fef2f2',
              color: hOk(k) ? '#065f46' : '#dc2626',
              border: `1px solid ${hOk(k) ? '#a7f3d0' : '#fecaca'}`,
            }}>{k.toUpperCase()}: {h[k] || '?'}</span>
          ))}
        </div>
      </div>
    </div>
  );
}
function BatchPanel() {
  const [batches, setBatches] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedBatch, setSelectedBatch] = useState(null);
  const [batchTasks, setBatchTasks] = useState([]);

  const load = () => {
    setLoading(true);
    api.listBatches(100).then(d => {
      setBatches(d.items || []);
      setLoading(false);
    }).catch(() => setLoading(false));
  };

  useEffect(() => { load(); }, []);

  const handleExport = async (id) => {
    try {
      const t = api.getToken();
      const r = await (await fetch(`/api/batches/${id}/export`, { method: 'POST', headers: t ? { Authorization: `Bearer ${t}` } : {} })).json();
      window.open(r.download_url || `/api/exports/${r.export_key}/download`, '_blank');
    } catch (e) { alert('导出失败: ' + (e.message || '')); }
  };

  const viewBatchDetails = async (batch) => {
    setSelectedBatch(batch);
    const t = api.getToken();
    const detail = await (await fetch(`/api/batches/${batch.batch_id || batch.id}`, { headers: t ? { Authorization: `Bearer ${t}` } : {} })).json();
    setBatchTasks(detail.tasks || []);
  };

  if (selectedBatch) {
    return (
      <div>
        <button className="btn btn-outline btn-sm" onClick={() => setSelectedBatch(null)} style={{ marginBottom: 16 }}>← 返回批次列表</button>
        <div className="card" style={{ marginBottom: 20 }}>
          <h3>{selectedBatch.name}</h3>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: 12, marginTop: 12, fontSize: 14 }}>
            <div>总数: <strong>{selectedBatch.total}</strong></div>
            <div>成功: <strong style={{ color: '#10b981' }}>{selectedBatch.success_count}</strong></div>
            <div>失败: <strong style={{ color: '#ef4444' }}>{selectedBatch.failed_count}</strong></div>
            <div>状态: <StatusBadge s={selectedBatch.status} /></div>
          </div>
        </div>
        <div className="card">
          <h3 style={{ marginBottom: 16 }}>任务明细</h3>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 14 }}>
            <thead><tr style={{ borderBottom: '2px solid #e5e7eb' }}>
              <th style={{ padding: '10px 14px', textAlign: 'left' }}>SKU</th>
              <th style={{ padding: '10px 14px', textAlign: 'center' }}>状态</th>
              <th style={{ padding: '10px 14px', textAlign: 'center' }}>审核</th>
              <th style={{ padding: '10px 14px', textAlign: 'left' }}>错误信息</th>
            </tr></thead>
            <tbody>
              {batchTasks.map(t => (
                <tr key={t.id} style={{ borderBottom: '1px solid #f3f4f6' }}>
                  <td style={{ padding: '10px 14px', fontWeight: 500 }}>{t.sku_id || '-'}</td>
                  <td style={{ padding: '10px 14px', textAlign: 'center' }}><StatusBadge s={t.status} /></td>
                  <td style={{ padding: '10px 14px', textAlign: 'center' }}><StatusBadge s={t.review_status || 'pending'} /></td>
                  <td style={{ padding: '10px 14px', fontSize: 13, color: '#ef4444', maxWidth: 300, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{t.error_message || '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  return (
    <div>
      <button className="btn btn-outline btn-sm" onClick={load} style={{ marginBottom: 16 }}>🔄 刷新</button>
      {loading ? <div style={{ textAlign: 'center', padding: 60 }}><div className="spinner"></div></div> : (
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 14 }}>
          <thead><tr style={{ borderBottom: '2px solid #e5e7eb' }}>
            <th style={{ padding: '10px 14px', textAlign: 'left' }}>名称</th>
            <th style={{ padding: '10px 14px', textAlign: 'center' }}>总数</th>
            <th style={{ padding: '10px 14px', textAlign: 'center' }}>成功</th>
            <th style={{ padding: '10px 14px', textAlign: 'center' }}>失败</th>
            <th style={{ padding: '10px 14px', textAlign: 'center' }}>状态</th>
            <th style={{ padding: '10px 14px', textAlign: 'left' }}>时间</th>
            <th style={{ padding: '10px 14px', textAlign: 'center' }}>操作</th>
          </tr></thead>
          <tbody>
            {batches.map(b => (
              <tr key={b.batch_id || b.id} style={{ borderBottom: '1px solid #f3f4f6' }}>
                <td style={{ padding: '10px 14px', fontWeight: 500 }}>{b.name}</td>
                <td style={{ padding: '10px 14px', textAlign: 'center' }}>{b.total}</td>
                <td style={{ padding: '10px 14px', textAlign: 'center', color: '#10b981' }}>{b.success_count}</td>
                <td style={{ padding: '10px 14px', textAlign: 'center', color: b.failed_count > 0 ? '#ef4444' : '#6b7280' }}>{b.failed_count}</td>
                <td style={{ padding: '10px 14px', textAlign: 'center' }}><StatusBadge s={b.status} /></td>
                <td style={{ padding: '10px 14px', fontSize: 13, color: '#6b7280' }}>{b.created_at?.substring(0, 19)}</td>
                <td style={{ padding: '10px 14px', textAlign: 'center', display: 'flex', gap: 4, justifyContent: 'center' }}>
                  <button onClick={() => viewBatchDetails(b)} style={{ fontSize: 13, color: '#4f46e5', background: 'none', border: 'none', cursor: 'pointer' }}>查看</button>
                  {b.success_count > 0 && <button onClick={() => handleExport(b.batch_id || b.id)} style={{ fontSize: 13, color: '#10b981', background: 'none', border: 'none', cursor: 'pointer' }}>导出</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
function ReviewPanel() {
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedTasks, setSelectedTasks] = useState(new Set());

  const load = () => {
    setLoading(true);
    api.listBatches(10).then(async d => {
      const all = [];
      for (const b of (d.items || []).slice(0, 5)) {
        try {
          const t = api.getToken();
          const detail = await (await fetch(`/api/batches/${b.batch_id || b.id}`, { headers: t ? { Authorization: `Bearer ${t}` } : {} })).json();
          (detail.tasks || []).forEach(t => all.push(t));
        } catch (_) {}
      }
      setTasks(all.filter(t => t.status === 'success'));
      setLoading(false);
    }).catch(() => setLoading(false));
  };

  useEffect(() => { load(); }, []);

  const review = async (taskId, status, notes) => {
    await api.reviewTask(taskId, status, notes);
    load();
  };

  const batchReview = async (status) => {
    if (selectedTasks.size === 0) {
      alert('请先选择任务');
      return;
    }
    if (!confirm(`确定要批量${status === 'approved' ? '通过' : '驳回'} ${selectedTasks.size} 个任务吗？`)) return;
    for (const taskId of selectedTasks) {
      await api.reviewTask(taskId, status, '');
    }
    setSelectedTasks(new Set());
    load();
  };

  const toggleSelect = (taskId) => {
    const newSet = new Set(selectedTasks);
    if (newSet.has(taskId)) {
      newSet.delete(taskId);
    } else {
      newSet.add(taskId);
    }
    setSelectedTasks(newSet);
  };

  return (
    <div>
      <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
        <button className="btn btn-outline btn-sm" onClick={load}>🔄 刷新</button>
        {selectedTasks.size > 0 && (
          <>
            <button className="btn btn-sm" onClick={() => batchReview('approved')} style={{ background: '#10b981', color: '#fff' }}>批量通过 ({selectedTasks.size})</button>
            <button className="btn btn-sm" onClick={() => batchReview('rejected')} style={{ background: '#ef4444', color: '#fff' }}>批量驳回 ({selectedTasks.size})</button>
          </>
        )}
      </div>
      {loading ? <div style={{ textAlign: 'center', padding: 60 }}><div className="spinner"></div></div> : (
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 14 }}>
          <thead><tr style={{ borderBottom: '2px solid #e5e7eb' }}>
            <th style={{ padding: '10px 14px', textAlign: 'center', width: 40 }}>
              <input type="checkbox" onChange={e => setSelectedTasks(e.target.checked ? new Set(tasks.map(t => t.id)) : new Set())} />
            </th>
            <th style={{ padding: '10px 14px', textAlign: 'left' }}>SKU</th>
            <th style={{ padding: '10px 14px', textAlign: 'center' }}>审核</th>
            <th style={{ padding: '10px 14px', textAlign: 'center' }}>质量分</th>
            <th style={{ padding: '10px 14px', textAlign: 'center' }}>操作</th>
          </tr></thead>
          <tbody>
            {tasks.map(t => (
              <tr key={t.id} style={{ borderBottom: '1px solid #f3f4f6' }}>
                <td style={{ padding: '10px 14px', textAlign: 'center' }}>
                  <input type="checkbox" checked={selectedTasks.has(t.id)} onChange={() => toggleSelect(t.id)} />
                </td>
                <td style={{ padding: '10px 14px', fontWeight: 500 }}>{t.sku_id || '-'}</td>
                <td style={{ padding: '10px 14px', textAlign: 'center' }}><StatusBadge s={t.review_status || 'pending'} /></td>
                <td style={{ padding: '10px 14px', textAlign: 'center' }}>{t.quality_score != null ? (t.quality_score * 100).toFixed(0) + '%' : '-'}</td>
                <td style={{ padding: '10px 14px', textAlign: 'center', display: 'flex', gap: 4, justifyContent: 'center' }}>
                  <button onClick={() => review(t.id, 'approved', '')} style={{ fontSize: 12, color: '#10b981', background: '#ecfdf5', border: '1px solid #a7f3d0', borderRadius: 4, padding: '3px 8px', cursor: 'pointer' }}>通过</button>
                  <button onClick={() => review(t.id, 'rejected', '')} style={{ fontSize: 12, color: '#ef4444', background: '#fef2f2', border: '1px solid #fecaca', borderRadius: 4, padding: '3px 8px', cursor: 'pointer' }}>驳回</button>
                </td>
              </tr>
            ))}
            {tasks.length === 0 && <tr><td colSpan={5} style={{ padding: 40, textAlign: 'center', color: '#6b7280' }}>暂无待审核任务</td></tr>}
          </tbody>
        </table>
      )}
    </div>
  );
}
function SettingsPanel() {
  const [users, setUsers] = useState([]);
  const [showAdd, setShowAdd] = useState(false);

  const loadUsers = () => {
    const t = api.getToken();
    fetch('/api/admin/users', { headers: t ? { Authorization: `Bearer ${t}` } : {} })
      .then(r => r.json()).then(setUsers).catch(() => {});
  };

  useEffect(() => { loadUsers(); }, []);

  const addUser = async () => {
    const uname = document.getElementById('newUser')?.value;
    const pass = document.getElementById('newPass')?.value;
    const role = document.getElementById('newRole')?.value;
    if (!uname || !pass) return;
    const t = api.getToken();
    await fetch('/api/admin/users', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${t}` },
      body: JSON.stringify({ username: uname, password: pass, role })
    });
    setShowAdd(false);
    loadUsers();
  };

  const toggleActive = async (id, active) => {
    const t = api.getToken();
    await fetch(`/api/admin/users/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${t}` },
      body: JSON.stringify({ is_active: !active })
    });
    loadUsers();
  };

  return (
    <div>
      <div className="card" style={{ marginBottom: 20 }}>
        <h3 style={{ marginBottom: 16 }}>系统参数</h3>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px 24px', fontSize: 14 }}>
          <div>默认输出尺寸：<strong>1200 × 1600</strong></div>
          <div>最大上传：<strong>20 MB</strong></div>
          <div>最大重试：<strong>2 次</strong></div>
          <div>最大批次：<strong>50 张</strong></div>
          <div>任务超时：<strong>600 秒</strong></div>
          <div>JWT 过期：<strong>1440 分钟</strong></div>
        </div>
        <p style={{ fontSize: 12, color: '#9ca3af', marginTop: 12 }}>修改方式：编辑 <code>.env</code> 文件对应参数</p>
      </div>

      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
          <h3>用户管理</h3>
          <button className="btn btn-outline btn-sm" onClick={() => setShowAdd(!showAdd)}>+ 新增用户</button>
        </div>
        {showAdd && (
          <div style={{ display: 'flex', gap: 8, marginBottom: 16, padding: 16, background: '#f9fafb', borderRadius: 8 }}>
            <input id="newUser" placeholder="用户名" style={{ flex: 1, padding: '8px 12px', border: '1.5px solid #d9dee8', borderRadius: 6, fontSize: 14 }} />
            <input id="newPass" type="password" placeholder="密码" style={{ flex: 1, padding: '8px 12px', border: '1.5px solid #d9dee8', borderRadius: 6, fontSize: 14 }} />
            <select id="newRole" style={{ padding: '8px 12px', border: '1.5px solid #d9dee8', borderRadius: 6, fontSize: 14 }}>
              <option value="operator">operator</option>
              <option value="admin">admin</option>
            </select>
            <button className="btn btn-primary btn-sm" onClick={addUser}>创建</button>
          </div>
        )}
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 14 }}>
          <thead><tr style={{ borderBottom: '2px solid #e5e7eb' }}>
            <th style={{ padding: '10px 14px', textAlign: 'left' }}>用户名</th>
            <th style={{ padding: '10px 14px', textAlign: 'center' }}>角色</th>
            <th style={{ padding: '10px 14px', textAlign: 'center' }}>状态</th>
            <th style={{ padding: '10px 14px', textAlign: 'left' }}>创建时间</th>
            <th style={{ padding: '10px 14px', textAlign: 'center' }}>操作</th>
          </tr></thead>
          <tbody>
            {users.map(u => (
              <tr key={u.id} style={{ borderBottom: '1px solid #f3f4f6' }}>
                <td style={{ padding: '10px 14px', fontWeight: 500 }}>{u.username}</td>
                <td style={{ padding: '10px 14px', textAlign: 'center', fontSize: 12 }}>
                  <span style={{ padding: '3px 10px', borderRadius: 20, background: u.role === 'admin' ? '#ede9fe' : '#f3f4f6', color: u.role === 'admin' ? '#6d28d9' : '#6b7280', fontWeight: 600 }}>{u.role}</span>
                </td>
                <td style={{ padding: '10px 14px', textAlign: 'center' }}>
                  <span style={{ color: u.is_active ? '#10b981' : '#ef4444', fontWeight: 600 }}>{u.is_active ? '启用' : '禁用'}</span>
                </td>
                <td style={{ padding: '10px 14px', fontSize: 13, color: '#6b7280' }}>{u.created_at?.substring(0, 19)}</td>
                <td style={{ padding: '10px 14px', textAlign: 'center' }}>
                  <button onClick={() => toggleActive(u.id, u.is_active)}
                    style={{ fontSize: 12, color: u.is_active ? '#ef4444' : '#10b981', background: 'none', border: 'none', cursor: 'pointer' }}>
                    {u.is_active ? '禁用' : '启用'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
function StatCard({ label, value, color }) {
  return (
    <div className="admin-stat-card">
      <div className="admin-stat-label">{label}</div>
      <div className="admin-stat-value" style={{ color }}>{value}</div>
    </div>
  );
}

function StatusBadge({ s }) {
  const map = {
    pending: { bg: '#fef3c7', color: '#92400e', text: '待处理' },
    processing: { bg: '#dbeafe', color: '#1e40af', text: '处理中' },
    success: { bg: '#d1fae5', color: '#065f46', text: '成功' },
    failed: { bg: '#fee2e2', color: '#991b1b', text: '失败' },
    completed: { bg: '#d1fae5', color: '#065f46', text: '完成' },
    approved: { bg: '#d1fae5', color: '#065f46', text: '通过' },
    rejected: { bg: '#fee2e2', color: '#991b1b', text: '驳回' },
    needs_retry: { bg: '#fed7aa', color: '#92400e', text: '需重试' },
  };
  const st = map[s] || { bg: '#f3f4f6', color: '#6b7280', text: s };
  return (
    <span style={{
      padding: '4px 12px', borderRadius: 20, fontSize: 12, fontWeight: 600,
      background: st.bg, color: st.color
    }}>{st.text}</span>
  );
}
