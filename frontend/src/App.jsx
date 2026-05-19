import { useState, useCallback } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { api } from './api';
import UserHomePage from './user/pages/UserHomePage';
import HistoryPage from './user/pages/HistoryPage';
import AdminLogin from './admin/pages/AdminLogin';
import AdminDashboard from './admin/pages/AdminDashboard';

function PasswordInput({ value, onChange, placeholder, autoFocus }) {
  const [show, setShow] = useState(false);
  return (
    <div style={{position:'relative'}}>
      <input
        type={show ? 'text' : 'password'}
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        autoFocus={autoFocus}
        style={{paddingRight:40}}
      />
      <button
        type="button"
        onClick={() => setShow(!show)}
        style={{
          position:'absolute', right:10, top:'50%', transform:'translateY(-50%)',
          background:'none', border:'none', cursor:'pointer', padding:4,
          color:'var(--text-muted)', fontSize:16, lineHeight:1,
        }}
        tabIndex={-1}
        aria-label={show ? '隐藏密码' : '显示密码'}
      >
        {show ? '🙈' : '👁'}
      </button>
    </div>
  );
}

function LoginModal({ onClose, onLogin, onSwitchToRegister }) {
  const [u, setU] = useState(''); const [p, setP] = useState('');
  const [err, setErr] = useState(''); const [loading, setLoading] = useState(false);
  const handle = async (e) => { e.preventDefault(); setErr(''); setLoading(true);
    try { await onLogin(u, p); onClose(); } catch(e) { setErr(e.message); } finally { setLoading(false); } };
  return (
    <div className="modal-overlay" onClick={(e) => e.target===e.currentTarget && onClose()}>
      <div className="modal-card">
        <button className="modal-close" onClick={onClose}>×</button>
        <h3>登录</h3>
        <p className="modal-sub">登录后可使用智能改款、模特视频等高级功能</p>
        {err && <div className="error-msg">{err}</div>}
        <form onSubmit={handle}>
          <div className="form-group"><label>用户名</label><input type="text" value={u} onChange={e=>setU(e.target.value)} placeholder="请输入用户名" autoFocus /></div>
          <div className="form-group"><label>密码</label><PasswordInput value={p} onChange={e=>setP(e.target.value)} placeholder="请输入密码" /></div>
          <button className="btn btn-primary btn-block" disabled={loading} style={{marginTop:8}}>{loading?'登录中...':'登录'}</button>
        </form>
        <p style={{textAlign:'center',marginTop:16,fontSize:13,color:'var(--text-secondary)'}}>
          还没有账号？<button onClick={onSwitchToRegister} style={{background:'none',border:'none',color:'var(--accent-blue)',cursor:'pointer',fontWeight:600,fontSize:13}}>立即注册</button>
        </p>
      </div>
    </div>
  );
}

function RegisterModal({ onClose, onRegister, onSwitchToLogin }) {
  const [u, setU] = useState(''); const [p, setP] = useState(''); const [p2, setP2] = useState('');
  const [nick, setNick] = useState('');
  const [err, setErr] = useState(''); const [loading, setLoading] = useState(false);
  const handle = async (e) => {
    e.preventDefault(); setErr('');
    if (!u.trim()) { setErr('请输入用户名'); return; }
    if (u.trim().length < 3) { setErr('用户名至少 3 个字符'); return; }
    if (u.trim().length > 30) { setErr('用户名最多 30 个字符'); return; }
    if (!/^[a-zA-Z0-9_一-鿿]+$/.test(u.trim())) { setErr('用户名只能包含字母、数字、下划线或中文'); return; }
    if (p.length < 6) { setErr('密码至少 6 个字符'); return; }
    if (p.length > 50) { setErr('密码最多 50 个字符'); return; }
    if (p !== p2) { setErr('两次密码不一致'); return; }
    setLoading(true);
    try { await onRegister(u.trim(), p, nick.trim()); onClose(); } catch(e) { setErr(e.message); } finally { setLoading(false); }
  };
  return (
    <div className="modal-overlay" onClick={(e) => e.target===e.currentTarget && onClose()}>
      <div className="modal-card">
        <button className="modal-close" onClick={onClose}>×</button>
        <h3>注册</h3>
        <p className="modal-sub">创建账号，免费体验 AI 服装生成</p>
        {err && <div className="error-msg">{err}</div>}
        <form onSubmit={handle}>
          <div className="form-group"><label>用户名</label><input type="text" value={u} onChange={e=>setU(e.target.value)} placeholder="3-30 个字符，字母/数字/中文" autoFocus /></div>
          <div className="form-group"><label>昵称（可选）</label><input type="text" value={nick} onChange={e=>setNick(e.target.value)} placeholder="不填则默认使用用户名" /></div>
          <div className="form-group"><label>密码</label><PasswordInput value={p} onChange={e=>setP(e.target.value)} placeholder="至少 6 个字符" /></div>
          <div className="form-group"><label>确认密码</label><PasswordInput value={p2} onChange={e=>setP2(e.target.value)} placeholder="再次输入密码" /></div>
          <button className="btn btn-primary btn-block" disabled={loading} style={{marginTop:8}}>{loading?'注册中...':'注册'}</button>
        </form>
        <p style={{textAlign:'center',marginTop:16,fontSize:13,color:'var(--text-secondary)'}}>
          已有账号？<button onClick={onSwitchToLogin} style={{background:'none',border:'none',color:'var(--accent-blue)',cursor:'pointer',fontWeight:600,fontSize:13}}>去登录</button>
        </p>
      </div>
    </div>
  );
}

function AdminGuard({ children }) {
  const [adminLoggedIn, setAdminLoggedIn] = useState(api.isLoggedIn() && (api.getRole() === 'admin' || api.getRole() === 'operator'));
  const [showLogin, setShowLogin] = useState(!adminLoggedIn);

  const handleLogin = useCallback(async (username, password) => {
    await api.login(username, password);
    setAdminLoggedIn(true);
    setShowLogin(false);
  }, []);

  const handleLogout = useCallback(() => {
    api.logout();
    setAdminLoggedIn(false);
    setShowLogin(true);
  }, []);

  if (!adminLoggedIn && showLogin) {
    return <AdminLogin onLogin={handleLogin} />;
  }
  return children({ onLogout: handleLogout });
}

export default function App() {
  const [authModal, setAuthModal] = useState(null); // null | 'login' | 'register'
  const [userLoggedIn, setUserLoggedIn] = useState(api.isLoggedIn());

  const handleUserLogin = useCallback(async (username, password) => {
    await api.login(username, password);
    setUserLoggedIn(true);
  }, []);

  const handleUserRegister = useCallback(async (username, password, nickname) => {
    await api.register(username, password, nickname);
    setUserLoggedIn(true);
  }, []);

  const handleLogout = useCallback(() => {
    api.logout();
    setUserLoggedIn(false);
  }, []);

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={
          <UserHomePage
            userLoggedIn={userLoggedIn}
            onLoginClick={() => setAuthModal('login')}
            onRegisterClick={() => setAuthModal('register')}
            onLogout={handleLogout}
          />
        } />

        <Route path="/history" element={
          userLoggedIn ? <HistoryPage /> : <Navigate to="/" replace />
        } />

        <Route path="/admin" element={
          <AdminGuard>
            {({ onLogout }) => <AdminDashboard onLogout={onLogout} />}
          </AdminGuard>
        } />

        <Route path="/admin/login" element={<Navigate to="/admin" replace />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>

      {authModal === 'login' && (
        <LoginModal
          onClose={() => setAuthModal(null)}
          onLogin={handleUserLogin}
          onSwitchToRegister={() => setAuthModal('register')}
        />
      )}
      {authModal === 'register' && (
        <RegisterModal
          onClose={() => setAuthModal(null)}
          onRegister={handleUserRegister}
          onSwitchToLogin={() => setAuthModal('login')}
        />
      )}
    </BrowserRouter>
  );
}
