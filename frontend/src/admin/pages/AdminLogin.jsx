import { useState } from 'react';
import { api } from '../../api';

export default function AdminLogin({ onLogin }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handle = async (e) => {
    e.preventDefault(); setError(''); setLoading(true);
    try { await api.login(username, password); onLogin(); }
    catch (err) { setError(err.message || '登录失败'); }
    finally { setLoading(false); }
  };

  return (
    <div className="login-page">
      <form className="login-card" onSubmit={handle} style={{maxWidth:400}}>
        <div className="logo">
          <div className="logo-icon">⚙️</div>
          <h1>管理员登录</h1>
          <p className="subtitle">内部后台管理系统</p>
        </div>
        {error && <div className="error-msg">{error}</div>}
        <div className="form-group"><label>用户名</label><input type="text" value={username} onChange={e=>setUsername(e.target.value)} autoFocus /></div>
        <div className="form-group"><label>密码</label><input type="password" value={password} onChange={e=>setPassword(e.target.value)} /></div>
        <button className="btn btn-primary btn-block" disabled={loading}>{loading?'登录中...':'登录'}</button>
        <p style={{textAlign:'center',marginTop:16,fontSize:12,color:'var(--c-text-muted)'}}>默认: admin / change_me_please</p>
      </form>
    </div>
  );
}
