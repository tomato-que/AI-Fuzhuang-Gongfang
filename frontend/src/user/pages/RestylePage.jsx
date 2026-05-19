import { useState, useEffect, useCallback } from 'react';
import { api } from '../../api';

export default function RestylePage() {
  const [assets, setAssets] = useState([]);
  const [selectedAsset, setSelectedAsset] = useState(null);
  const [form, setForm] = useState({
    title: '',
    garment_category: 'jacket',
    restyle_type: 'color_and_style',
    target_style: '',
    target_color: '',
    output_count: 4,
  });
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState('create');

  const loadAssets = useCallback(async () => {
    try {
      const t = api.getToken();
      const res = await fetch('/api/user/assets?asset_type=raw_image', {
        headers: t ? { Authorization: `Bearer ${t}` } : {}
      });
      const data = await res.json();
      if (data.success) setAssets(data.data.items || []);
    } catch (e) {}
  }, []);

  const loadJobs = useCallback(async () => {
    try {
      const t = api.getToken();
      const res = await fetch('/api/user/restyle/jobs', {
        headers: t ? { Authorization: `Bearer ${t}` } : {}
      });
      const data = await res.json();
      if (data.success) setJobs(data.data.items || []);
    } catch (e) {}
  }, []);

  useEffect(() => { loadAssets(); loadJobs(); }, [loadAssets, loadJobs]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!selectedAsset) { alert('请选择一张输入图片'); return; }
    if (!form.title.trim()) { alert('请输入任务标题'); return; }

    setLoading(true);
    try {
      const t = api.getToken();
      const res = await fetch('/api/user/restyle/jobs', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: t ? `Bearer ${t}` : ''
        },
        body: JSON.stringify({
          input_asset_id: selectedAsset.id,
          title: form.title,
          garment_category: form.garment_category,
          restyle_type: form.restyle_type,
          target_style: form.target_style,
          target_color: form.target_color,
          output_count: form.output_count,
          idempotency_key: `${Date.now()}-${Math.random()}`
        })
      });
      const data = await res.json();
      if (data.success) {
        alert('智能改款任务已创建！');
        setActiveTab('jobs');
        loadJobs();
      } else {
        alert(data.error?.message || '创建失败');
      }
    } catch (e) {
      alert('创建失败: ' + e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: 1200, margin: '0 auto', padding: 24 }}>
      <h1 style={{ marginBottom: 24 }}>智能改款</h1>

      <div style={{ display: 'flex', gap: 8, marginBottom: 24 }}>
        <button
          className={activeTab === 'create' ? 'btn btn-primary' : 'btn btn-outline'}
          onClick={() => setActiveTab('create')}
        >创建任务</button>
        <button
          className={activeTab === 'jobs' ? 'btn btn-primary' : 'btn btn-outline'}
          onClick={() => setActiveTab('jobs')}
        >任务列表</button>
      </div>

      {activeTab === 'create' && (
        <div>
          <h3>1. 选择输入图片</h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(150px, 1fr))', gap: 12, marginBottom: 24 }}>
            {assets.map(a => (
              <div
                key={a.id}
                onClick={() => setSelectedAsset(a)}
                style={{
                  border: selectedAsset?.id === a.id ? '3px solid #4f46e5' : '1px solid #e5e7eb',
                  borderRadius: 8,
                  padding: 8,
                  cursor: 'pointer',
                  textAlign: 'center'
                }}
              >
                <img src={a.preview_url} alt={a.filename} style={{ width: '100%', height: 120, objectFit: 'cover', borderRadius: 4 }} />
                <div style={{ fontSize: 12, marginTop: 4, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{a.filename}</div>
              </div>
            ))}
            {assets.length === 0 && <div style={{ color: '#6b7280', padding: 20 }}>暂无图片，请先上传</div>}
          </div>

          <h3>2. 配置改款参数</h3>
          <form onSubmit={handleSubmit} style={{ maxWidth: 600 }}>
            <div className="form-group">
              <label>任务标题</label>
              <input type="text" value={form.title} onChange={e => setForm({...form, title: e.target.value})} placeholder="例如：黑色夹克改成春夏浅色款" />
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
              <div className="form-group">
                <label>服装类别</label>
                <select value={form.garment_category} onChange={e => setForm({...form, garment_category: e.target.value})}>
                  <option value="jacket">夹克</option>
                  <option value="coat">大衣</option>
                  <option value="shirt">衬衫</option>
                  <option value="t_shirt">T恤</option>
                  <option value="sweater">毛衣</option>
                  <option value="pants">裤子</option>
                  <option value="jeans">牛仔裤</option>
                  <option value="shorts">短裤</option>
                  <option value="suit">西装</option>
                  <option value="other">其他</option>
                </select>
              </div>

              <div className="form-group">
                <label>改款类型</label>
                <select value={form.restyle_type} onChange={e => setForm({...form, restyle_type: e.target.value})}>
                  <option value="color">改颜色</option>
                  <option value="fabric">改面料</option>
                  <option value="collar">改领型</option>
                  <option value="sleeve">改袖型</option>
                  <option value="fit">改版型</option>
                  <option value="style">改风格</option>
                  <option value="color_and_style">改颜色和风格</option>
                  <option value="detail">改细节</option>
                  <option value="custom">自定义</option>
                </select>
              </div>
            </div>

            <div className="form-group">
              <label>目标风格描述</label>
              <textarea
                value={form.target_style}
                onChange={e => setForm({...form, target_style: e.target.value})}
                placeholder="例如：lightweight spring summer casual menswear"
                rows={3}
              />
            </div>

            <div className="form-group">
              <label>目标颜色</label>
              <input type="text" value={form.target_color} onChange={e => setForm({...form, target_color: e.target.value})} placeholder="例如：beige" />
            </div>

            <div className="form-group">
              <label>输出数量：{form.output_count} 张</label>
              <input
                type="range"
                min={1}
                max={6}
                value={form.output_count}
                onChange={e => setForm({...form, output_count: parseInt(e.target.value)})}
              />
            </div>

            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? '创建中...' : '创建改款任务'}
            </button>
          </form>
        </div>
      )}

      {activeTab === 'jobs' && (
        <div>
          <button className="btn btn-outline btn-sm" onClick={loadJobs} style={{ marginBottom: 16 }}>刷新</button>
          {jobs.length === 0 ? (
            <div style={{ textAlign: 'center', padding: 40, color: '#6b7280' }}>暂无任务</div>
          ) : (
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 14 }}>
              <thead>
                <tr style={{ borderBottom: '2px solid #e5e7eb' }}>
                  <th style={{ padding: '10px 14px', textAlign: 'left' }}>标题</th>
                  <th style={{ padding: '10px 14px', textAlign: 'center' }}>类别</th>
                  <th style={{ padding: '10px 14px', textAlign: 'center' }}>类型</th>
                  <th style={{ padding: '10px 14px', textAlign: 'center' }}>状态</th>
                  <th style={{ padding: '10px 14px', textAlign: 'center' }}>输出</th>
                  <th style={{ padding: '10px 14px', textAlign: 'left' }}>时间</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map(job => (
                  <tr key={job.job_id} style={{ borderBottom: '1px solid #f3f4f6' }}>
                    <td style={{ padding: '10px 14px' }}>{job.title}</td>
                    <td style={{ padding: '10px 14px', textAlign: 'center' }}>{job.garment_category}</td>
                    <td style={{ padding: '10px 14px', textAlign: 'center' }}>{job.restyle_type}</td>
                    <td style={{ padding: '10px 14px', textAlign: 'center' }}>
                      <span style={{
                        padding: '4px 12px', borderRadius: 20, fontSize: 12, fontWeight: 600,
                        background: job.status === 'succeeded' ? '#d1fae5' : job.status === 'failed' ? '#fee2e2' : '#fef3c7',
                        color: job.status === 'succeeded' ? '#065f46' : job.status === 'failed' ? '#991b1b' : '#92400e'
                      }}>{job.status}</span>
                    </td>
                    <td style={{ padding: '10px 14px', textAlign: 'center' }}>{job.output_count}</td>
                    <td style={{ padding: '10px 14px', fontSize: 13, color: '#6b7280' }}>{job.created_at?.substring(0, 19)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}
