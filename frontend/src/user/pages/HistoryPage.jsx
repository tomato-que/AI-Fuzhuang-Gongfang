import { useState, useEffect, useCallback } from 'react';
import { api } from '../../api';

export default function HistoryPage() {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [page, setPage] = useState(0);
  const PAGE_SIZE = 20;

  const [deleting, setDeleting] = useState(null); // task_id being deleted

  const fetchHistory = useCallback(async (offset = 0) => {
    setLoading(true);
    setError('');
    try {
      const data = await api.getMyHistory(PAGE_SIZE, offset);
      setItems(data.items || []);
      setTotal(data.total || 0);
    } catch (e) {
      setError(e.message || '加载失败');
    } finally {
      setLoading(false);
    }
  }, []);

  const handleDelete = async (taskId) => {
    if (!confirm('确定删除这条记录？')) return;
    setDeleting(taskId);
    try {
      await api.deleteHistoryItem(taskId);
      setItems(prev => prev.filter(i => i.task_id !== taskId));
      setTotal(prev => prev - 1);
    } catch (e) {
      setError(e.message || '删除失败');
    } finally {
      setDeleting(null);
    }
  };

  useEffect(() => { fetchHistory(page * PAGE_SIZE); }, [page, fetchHistory]);

  const downloadImage = async (url, format) => {
    try {
      const r = await fetch(url);
      const b = await r.blob();
      const u = URL.createObjectURL(b);
      const a = document.createElement('a');
      a.href = u;
      a.download = `image_${Date.now()}.${format || 'jpg'}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(u);
    } catch (_) {
      window.open(url);
    }
  };

  const totalPages = Math.ceil(total / PAGE_SIZE);

  return (
    <div style={{ maxWidth: 1100, margin: '0 auto', padding: '32px 16px' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 24 }}>
        <div>
          <h2 style={{ fontSize: 22, fontWeight: 700, margin: 0 }}>生成历史</h2>
          <p style={{ fontSize: 13, color: 'var(--text-muted)', margin: '4px 0 0' }}>最近 7 天的生成记录（共 {total} 条）</p>
        </div>
        <a href="/" style={{ fontSize: 14, color: 'var(--primary)', textDecoration: 'none' }}>← 返回生成</a>
      </div>
      {error && <div style={{ padding: 16, background: '#fef2f2', borderRadius: 8, color: '#dc2626', marginBottom: 16 }}>{error}</div>}

      {loading ? (
        <div style={{ textAlign: 'center', padding: 60, color: 'var(--text-muted)' }}>加载中...</div>
      ) : items.length === 0 ? (
        <div style={{ textAlign: 'center', padding: 60, color: 'var(--text-muted)' }}>
          <p style={{ fontSize: 16 }}>暂无生成记录</p>
          <p style={{ fontSize: 13 }}>生成的图片会在这里保留 7 天</p>
        </div>
      ) : (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: 16 }}>
            {items.map(item => (
              <div key={item.task_id} style={{ background: '#fff', borderRadius: 'var(--r-lg)', border: '1px solid #edf1f7', overflow: 'hidden', boxShadow: 'var(--shadow)', transition: 'transform .15s', cursor: 'pointer' }}
                onMouseEnter={e => e.currentTarget.style.transform = 'translateY(-2px)'}
                onMouseLeave={e => e.currentTarget.style.transform = ''}>
                <div style={{ position: 'relative', paddingTop: '133%', background: '#f8f9fa' }}>
                  <img src={item.output_url} alt={item.sku_label} loading="lazy"
                    style={{ position: 'absolute', top: 0, left: 0, width: '100%', height: '100%', objectFit: 'cover' }} />
                </div>
                <div style={{ padding: '12px 14px' }}>
                  <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 4, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {item.sku_label || '生成图片'}
                  </div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 8 }}>
                    {item.output_width}×{item.output_height} · {item.output_format?.toUpperCase()} · {new Date(item.created_at).toLocaleDateString('zh-CN', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}
                  </div>
                  <div style={{ display: 'flex', gap: 6 }}>
                    <button className="btn btn-outline" style={{ flex: 1, fontSize: 12, padding: '6px 0' }}
                      onClick={() => downloadImage(item.output_url, item.output_format)}>
                      下载
                    </button>
                    <button className="btn btn-outline" style={{ fontSize: 12, padding: '6px 10px', color: '#dc2626', borderColor: '#fecaca' }}
                      disabled={deleting === item.task_id}
                      onClick={() => handleDelete(item.task_id)}>
                      {deleting === item.task_id ? '...' : '删除'}
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {totalPages > 1 && (
            <div style={{ display: 'flex', justifyContent: 'center', gap: 8, marginTop: 24 }}>
              <button className="btn btn-outline" disabled={page === 0} onClick={() => setPage(p => p - 1)}>上一页</button>
              <span style={{ lineHeight: '36px', fontSize: 13, color: 'var(--text-muted)' }}>{page + 1} / {totalPages}</span>
              <button className="btn btn-outline" disabled={page >= totalPages - 1} onClick={() => setPage(p => p + 1)}>下一页</button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
