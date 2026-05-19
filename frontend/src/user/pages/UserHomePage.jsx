import { useState, useRef, useEffect, useCallback } from 'react';
import { api } from '../../api';

const MODES = [
  { key: 'ai_generate_default', title: 'AI 生图', sub: '上传服装图，AI 自动生成电商模特展示图' },
  { key: 'image_to_image_reference', title: '图生图', sub: '上传服装图+参考图，AI 融合生成新风格' },
  { key: 'smart_redesign', title: '智能改款', sub: 'AI 智能改款面料、颜色、版型' },
  { key: 'model_video', title: '模特视频', sub: '上传服装图，AI 生成模特展示短视频' },
];

const RESTYLE_TYPES = [
  { key: 'color', label: '改颜色' },
  { key: 'fabric', label: '改面料' },
  { key: 'collar', label: '改领型' },
  { key: 'sleeve', label: '改袖型' },
  { key: 'fit', label: '改版型' },
  { key: 'style', label: '改风格' },
  { key: 'color_and_style', label: '颜色+风格' },
  { key: 'detail', label: '改细节' },
];

const RESTYLE_TARGET_CONFIG = {
  color:           { label: '目标颜色', items: ['黑色','白色','灰色','米色','卡其','蓝色','军绿','酒红','驼色','藏青','浅灰','奶油白'] },
  fabric:          { label: '目标面料', items: ['纯棉','亚麻','丝绸','羊毛','涤纶','尼龙','灯芯绒','牛仔','皮革','麂皮','针织','府绸','华达呢','冲锋衣面料'] },
  collar:          { label: '目标领型', items: ['圆领','V领','翻领','立领','POLO领','连帽','方领','一字领','高领','西装领','青果领','棒球领'] },
  sleeve:          { label: '目标袖型', items: ['短袖','长袖','七分袖','无袖','灯笼袖','泡泡袖','插肩袖','蝙蝠袖','喇叭袖','落肩袖'] },
  fit:             { label: '目标版型', items: ['修身','常规','宽松','oversize','直筒','A字','H型','茧型','收腰','廓形'] },
  style:           { label: '目标风格', items: ['商务','休闲','运动','街头','复古','极简','工装','学院','日系','韩系','美式','英伦'] },
  color_and_style: { label: '目标颜色', items: ['黑色','白色','灰色','米色','卡其','蓝色','军绿','酒红','驼色','藏青','浅灰','奶油白'] },
  detail:          { label: '目标细节', items: ['加口袋','去口袋','加拉链','加纽扣','加刺绣','加印花','加条纹','加格纹','加拼接','加流苏','加铆钉','加蕾丝'] },
  custom:          { label: '目标方向', items: [] },
};

const GARMENT_TYPES = ['jacket','coat','shirt','t_shirt','sweater','pants','jeans','shorts','suit','other'];
const GARMENT_LABELS = { jacket:'夹克', coat:'大衣', shirt:'衬衫', t_shirt:'T恤', sweater:'毛衣', pants:'裤子', jeans:'牛仔裤', shorts:'短裤', suit:'西装', other:'其他' };

const VIDEO_TYPES = ['tryon_showcase','product_display','detail_closeup','ecommerce_short'];
const VIDEO_LABELS = { tryon_showcase:'试穿展示', product_display:'产品展示', detail_closeup:'细节特写', ecommerce_short:'电商短视频' };
const MOTION_PRESETS = ['standing','slow_turn','walking','pose_change','detail_zoom'];
const MOTION_LABELS = { standing:'站立展示', slow_turn:'慢速转身', walking:'走路展示', pose_change:'换姿势', detail_zoom:'细节缩放' };
const ASPECT_RATIOS = ['9:16','1:1','4:5','16:9'];
const FPS_OPTIONS = [16, 24, 30];

const STYLE_FILTERS_AI = ['默认电商主图','高级灰背景','纯白干净背景','轻奢质感','韩系清爽','欧美简约','杂志大片感','自然光真实感','高级棚拍感','街头氛围感','秋冬暖调','夏季清爽感'];
const STYLE_FILTERS_I2I = ['默认电商质感','高级灰背景','纯白干净背景','轻奢质感','韩系清爽','欧美简约','杂志大片感','自然光真实感','高级棚拍感','街头氛围感','秋冬暖调','夏季清爽感'];
const GEN_FOCUS_AI = ['突出服装主体','生成真实模特上身','背景简洁干净','增强面料质感','提升商业高级感','保持自然真实','适合作为主图','适合作为详情图'];
const GEN_FOCUS_I2I = ['服装上身更自然','背景更干净','构图更高级','光线更柔和','保持真实质感','突出服装主体','优化为主图效果','优化为详情图效果'];
const PRESERVE_ITEMS = ['保留款式','保留颜色','保留图案','保留纹理','保留版型','保留面料质感','保留领口袖口细节','保留纽扣拉链细节'];
const REF_USAGE = ['参考模特','参考姿势','参考场景','参考构图','参考光影','参考整体风格'];

const AI_PROMPT = '请根据用户上传的服装图片，生成一张高质量电商服装展示图。以服装为核心主体，严格保留服装原有款式、颜色、图案、纹理、材质、面料质感和版型结构，生成真实自然的模特穿着效果。画面背景干净，光线明亮自然，构图居中，突出服装细节和整体穿着效果。整体画面清晰、真实、高级、商业化。';
const I2I_PROMPT = '请根据用户上传的服装图和参考图生成一张高质量图生图结果。以服装图中的衣服为核心主体，严格保留服装的款式、颜色、图案、纹理、材质、面料质感、版型结构和关键细节。参考图仅用于参考模特、姿势、场景、构图、光影或整体风格，不要改变服装本身设计。';

const MOCK_SVG = 'data:image/svg+xml,' + encodeURIComponent(
  '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="800"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#dbeafe"/><stop offset="1" stop-color="#ede9fe"/></linearGradient></defs><rect width="600" height="800" fill="url(#g)"/><circle cx="300" cy="280" r="90" fill="#fff" opacity="0.7"/><text x="300" y="300" text-anchor="middle" font-size="52">✨</text><text x="300" y="380" text-anchor="middle" font-size="22" fill="#1e3a5f" font-family="sans-serif" font-weight="700">AI 生成结果</text><text x="300" y="415" text-anchor="middle" font-size="13" fill="#6b7280" font-family="sans-serif">MockProvider · 1200x1600 · JPG</text><rect x="100" y="450" width="400" height="1.5" fill="#e5e7eb"/><text x="300" y="490" text-anchor="middle" font-size="12" fill="#9ca3af" font-family="sans-serif">AI 服装工作室</text></svg>'
);

function composePrompt(mode, userPrompt, state) {
  const base = mode === 'ai_generate_default' ? AI_PROMPT : I2I_PROMPT;
  const parts = [base];
  if (mode === 'image_to_image_reference' && state.refUsage?.length) parts.push('参考图用于：'+state.refUsage.join('、')+'。');
  if (state.styleFilter) parts.push('风格方向：'+state.styleFilter+'。');
  if (state.genFocus?.length) parts.push('生成要求：'+state.genFocus.join('，')+'。');
  if (state.preserveItems?.length) parts.push('必须保留：'+state.preserveItems.join('，')+'。');
  if (userPrompt?.trim()) parts.push('补充要求：'+userPrompt.trim()+'。');
  return parts.join(' ');
}

export default function UserHomePage({ onLoginClick, onRegisterClick, onLogout, userLoggedIn }) {
  const gRef = useRef(null); const rRef = useRef(null);
  const [mode, setMode] = useState('image_to_image_reference');
  const [gFiles, setGFiles] = useState([]); const [gPrevs, setGPrevs] = useState([]);
  const [rFile, setRFile] = useState(null); const [rPrev, setRPrev] = useState(null);
  const [outFmt, setOutFmt] = useState('jpg');

  const [styleF, setStyleF] = useState('');
  const [genF, setGenF] = useState([]);
  const [preserve, setPreserve] = useState([]);
  const [refU, setRefU] = useState([]);
  const [styleF2, setStyleF2] = useState('');
  const [genF2, setGenF2] = useState([]);
  const [preserve2, setPreserve2] = useState([]);

  // 智能改款状态
  const [restyleGarment, setRestyleGarment] = useState('jacket');
  const [restyleType, setRestyleType] = useState('color_and_style');
  const [restyleColor, setRestyleColor] = useState('');
  const [restyleStyle, setRestyleStyle] = useState('');
  const [restyleCount, setRestyleCount] = useState(4);

  // 模特视频状态
  const [videoType, setVideoType] = useState('tryon_showcase');
  const [motionPreset, setMotionPreset] = useState('slow_turn');
  const [aspectRatio, setAspectRatio] = useState('9:16');
  const [durationSec, setDurationSec] = useState(5);
  const [fps, setFps] = useState(24);
  const [videoScene, setVideoScene] = useState('');

  // 上传资产 ID（用于 restyle 和 video）
  const [assetId, setAssetId] = useState(null);

  const [prompt, setPrompt] = useState('');
  const [status, setStatus] = useState(() => {
    const saved = sessionStorage.getItem('genStatus');
    return saved || 'idle';
  });
  const [result, setResult] = useState(() => {
    const saved = sessionStorage.getItem('genResult');
    return saved ? JSON.parse(saved) : null;
  });
  const [error, setError] = useState('');
  const [siteLocked, setSiteLocked] = useState(false);

  // 保存状态到 sessionStorage
  useEffect(() => {
    if (status === 'generating' || status === 'success') {
      sessionStorage.setItem('genStatus', status);
      if (result) sessionStorage.setItem('genResult', JSON.stringify(result));
    } else if (status === 'idle') {
      sessionStorage.removeItem('genStatus');
      sessionStorage.removeItem('genResult');
    }
  }, [status, result]);

  // 轮询检查客户端是否被关闭
  useEffect(() => {
    const check = () => {
      fetch('/api/system/lock-status').then(r => r.json()).then(d => {
        setSiteLocked(d.locked === true);
      }).catch(() => {});
    };
    check();
    const timer = setInterval(check, 5000);
    return () => clearInterval(timer);
  }, []);

  const isAi = mode === 'ai_generate_default'; const isI2i = mode === 'image_to_image_reference';
  const sF = isAi ? styleF : styleF2; const setSF = isAi ? setStyleF : setStyleF2;
  const gF = isAi ? genF : genF2; const setGF = isAi ? setGenF : setGenF2;
  const pV = isAi ? preserve : preserve2; const setPV = isAi ? setPreserve : setPreserve2;

  const MAX_FILES = 10;
  const handleFiles = (fileList) => {
    const newFiles = Array.from(fileList).filter(f => {
      if (!['image/jpeg','image/png','image/webp'].includes(f.type)) return false;
      if (f.size > 20*1024*1024) return false;
      return true;
    });
    if (!newFiles.length) { setError('仅支持 jpg/png/webp，单张不超过 20MB'); return; }
    const total = gFiles.length + newFiles.length;
    if (total > MAX_FILES) { setError(`最多上传 ${MAX_FILES} 张图片`); return; }
    setError('');
    newFiles.forEach(f => {
      const r = new FileReader();
      r.onload = e => { setGPrevs(prev => [...prev, e.target.result]); };
      r.readAsDataURL(f);
    });
    setGFiles(prev => [...prev, ...newFiles]);
    if (gRef.current) gRef.current.value = '';
  };
  const removeGFile = (idx) => {
    setGFiles(prev => prev.filter((_, i) => i !== idx));
    setGPrevs(prev => prev.filter((_, i) => i !== idx));
  };
  const handleRefFile = (f) => {
    if (!f) return;
    if (!['image/jpeg','image/png','image/webp'].includes(f.type)) { setError('仅支持 jpg/png/webp'); return; }
    if (f.size>20*1024*1024) { setError('图片不超过 20MB'); return; }
    setError(''); setRFile(f); if(rRef.current) rRef.current.value='';
    const r = new FileReader(); r.onload=e=>setRPrev(e.target.result); r.readAsDataURL(f);
  };
  const removeRef = () => { setRFile(null); setRPrev(null); if(rRef.current) rRef.current.value=''; };
  const reset = () => {
    setStatus('idle'); setResult(null); setError('');
    setGFiles([]); setGPrevs([]); setRFile(null); setRPrev(null); setAssetId(null);
    if(gRef.current)gRef.current.value=''; if(rRef.current)rRef.current.value='';
    sessionStorage.removeItem('genStatus'); sessionStorage.removeItem('genResult');
  };
  const tog = (v, arr, set) => set(arr.includes(v)?arr.filter(x=>x!==v):[...arr,v]);

  const generate = async () => {
    if (gFiles.length === 0) { setError('请上传服装图'); return; }
    if (isI2i && !rFile) { setError('请上传参考图'); return; }
    setError(''); setStatus('generating'); setResult(null);

    // 智能改款：多图 → 多任务
    if (mode === 'smart_redesign') {
      if (!api.isLoggedIn()) { setError('请先登录或注册后使用此功能'); setStatus('failed'); return; }
      try {
        const t = api.getToken();
        const jobs = [];
        for (const file of gFiles) {
          const fd = new FormData(); fd.append('file', file);
          const uploadRes = await fetch('/api/user/assets/upload', { method: 'POST', headers: t ? { Authorization: `Bearer ${t}` } : {}, body: fd });
          const uploadData = await uploadRes.json();
          if (!uploadData.success) { jobs.push({ error: uploadData.error?.message || '上传失败', fileName: file.name }); continue; }
          const newAssetId = uploadData.data.asset_id;
          const isColorType = restyleType === 'color' || restyleType === 'color_and_style';
          const tagValue = restyleColor || '';
          const textValue = restyleStyle || '';
          let targetStyle, targetColor;
          if (isColorType) { targetColor = tagValue || null; targetStyle = textValue || null; }
          else { targetColor = null; targetStyle = [tagValue, textValue].filter(Boolean).join('，') || null; }
          const apiBody = {
            input_asset_id: newAssetId,
            title: `${GARMENT_LABELS[restyleGarment]}${RESTYLE_TYPES.find(r=>r.key===restyleType)?.label||''} - ${textValue||tagValue||'改款'}`,
            garment_category: restyleGarment, restyle_type: restyleType,
            target_style: targetStyle, target_color: targetColor,
            output_count: restyleCount, idempotency_key: `${Date.now()}-${Math.random()}`
          };
          const res = await fetch('/api/user/restyle/jobs', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${t}` }, body: JSON.stringify(apiBody) });
          const data = await res.json();
          if (data.success) { jobs.push({ job_id: data.data.job_id, status: data.data.status, fileName: file.name }); }
          else { jobs.push({ error: data.error?.message || '创建失败', fileName: file.name }); }
        }
        setStatus('success');
        setResult({ jobs, mode: '智能改款', multi: true });
      } catch (e) { setError('创建任务失败: ' + (e.message || '')); setStatus('failed'); }
      return;
    }

    // 模特视频：保持单文件
    if (mode === 'model_video') {
      if (!api.isLoggedIn()) { setError('请先登录或注册后使用此功能'); setStatus('failed'); return; }
      try {
        const fd = new FormData(); fd.append('file', gFiles[0]);
        const t = api.getToken();
        const uploadRes = await fetch('/api/user/assets/upload', { method: 'POST', headers: t ? { Authorization: `Bearer ${t}` } : {}, body: fd });
        const uploadData = await uploadRes.json();
        if (!uploadData.success) { setError(uploadData.error?.message || '上传失败'); setStatus('failed'); return; }
        const newAssetId = uploadData.data.asset_id; setAssetId(newAssetId);
        const apiBody = {
          input_asset_id: newAssetId,
          title: `模特视频 - ${VIDEO_LABELS[videoType]} ${MOTION_LABELS[motionPreset]}`,
          model_template_id: 'male_model_001', video_type: videoType,
          scene_style: videoScene || null, motion_preset: motionPreset,
          duration_seconds: durationSec, aspect_ratio: aspectRatio,
          width: aspectRatio.startsWith('9:16')||aspectRatio.startsWith('4:5') ? 1080 : 1920,
          height: aspectRatio.startsWith('9:16')||aspectRatio.startsWith('4:5') ? 1920 : 1080,
          fps: fps, idempotency_key: `${Date.now()}-${Math.random()}`
        };
        const res = await fetch('/api/user/model-videos/jobs', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${t}` }, body: JSON.stringify(apiBody) });
        const data = await res.json();
        if (data.success) { setStatus('success'); setResult({ job_id: data.data.job_id, status: data.data.status, mode: '模特视频', message: data.data.message }); }
        else { setError(data.error?.message || '创建失败'); setStatus('failed'); }
      } catch (e) { setError('创建任务失败: ' + (e.message || '')); setStatus('failed'); }
      return;
    }

    // AI生图/图生图：多图并行提交
    const finalP = composePrompt(mode, prompt, { styleFilter:sF, genFocus:gF, preserveItems:pV, refUsage:isI2i?refU:[] });
    try {
      const t = api.getToken();
      const uploadHeaders = t ? { Authorization: `Bearer ${t}` } : {};
      const submissions = gFiles.map(async (file) => {
        const fd = new FormData();
        fd.append('file', file);
        if (isI2i && rFile) fd.append('reference_file', rFile);
        fd.append('mode', isAi ? 'ai_generate' : 'image_to_image');
        fd.append('prompt', finalP);
        fd.append('width', '1200'); fd.append('height', '1600');
        fd.append('output_format', outFmt);
        const res = await fetch('/api/ai-image/generate', { method: 'POST', headers: uploadHeaders, body: fd });
        if (!res.ok) { const errText = await res.text(); throw new Error(errText.substring(0, 200) || `HTTP ${res.status}`); }
        const data = await res.json();
        if (!data.success) throw new Error(data.detail || data.error?.message || '生成请求失败');
        return { task_id: data.task_id, fileName: file.name };
      });
      const results = await Promise.allSettled(submissions);
      const tasks = results.map((r, i) => r.status === 'fulfilled' ? r.value : { error: r.reason?.message || '提交失败', fileName: gFiles[i]?.name });
      setStatus('success');
      setResult({ tasks, mode: isAi ? 'AI 生图' : '图生图', multi: true });
    } catch (e) { setError('请求失败: ' + (e.message || '')); setStatus('failed'); }
  };

  const btnOff = status==='generating' || gFiles.length===0;
  const fileCount = gFiles.length > 1 ? ` (${gFiles.length}张)` : '';
  const btnTxt = isAi?`开始 AI 生图${fileCount}`:isI2i?`开始图生图${fileCount}`:mode==='smart_redesign'?`开始智能改款${fileCount}`:'开始生成视频';
  const genMsg = isAi?'正在识别服装款式、颜色、纹理和版型，生成电商模特展示图……'
    :isI2i?'正在融合服装图与参考图，生成新风格展示图……'
    :mode==='smart_redesign'?'正在根据改款参数生成改款效果图……'
    :'正在生成模特展示短视频……';

  // ---- 客户端已关闭 ----
  if (siteLocked) {
    return (
      <div style={{minHeight:'100vh',display:'flex',alignItems:'center',justifyContent:'center',background:'linear-gradient(180deg, #eaf6ff 0%, #f6f9ff 42%, #fff 100%)',fontFamily:"'Inter','PingFang SC',sans-serif"}}>
        <div style={{textAlign:'center',padding:40}}>
          <div style={{fontSize:64,marginBottom:16}}>🔒</div>
          <h1 style={{fontSize:28,fontWeight:700,color:'#1a1a2e',marginBottom:8}}>客户端暂时关闭</h1>
          <p style={{fontSize:16,color:'#6b7280',marginBottom:24}}>系统正在维护中，请稍后再来。</p>
          <p style={{fontSize:13,color:'#9ca3af'}}>如有疑问请联系管理员</p>
        </div>
      </div>
    );
  }

  return (<>
    <nav className="navbar"><div className="nav-inner">
      <a href="/" className="nav-brand">
        <span className="brand-logo" style={{background:'linear-gradient(135deg,#4f46e5,#818cf8,#a78bfa)',width:32,height:32,borderRadius:8,display:'flex',alignItems:'center',justifyContent:'center',color:'#fff',fontWeight:800,fontSize:14}}>B</span>
        <span className="brand-name">AI<span style={{color:'#ef4444'}}>服装</span>工作室</span>
      </a>
      <div className="nav-center"></div>
      <div className="nav-right">
        {userLoggedIn?(
          <div style={{display:'flex',alignItems:'center',gap:10}}>
            <a href="/history" style={{fontSize:13,color:'var(--accent-blue)',textDecoration:'none',fontWeight:500}}>历史记录</a>
            <span style={{fontSize:14,fontWeight:600,color:'var(--text-body)'}}>{api.getNickname()}</span>
            <span style={{fontSize:12,padding:'3px 8px',borderRadius:12,background:'#eef4ff',color:'var(--accent-blue)',fontWeight:500}}>{api.getRole()==='admin'?'管理员':api.getRole()==='operator'?'操作员':'用户'}</span>
            <button className="btn btn-outline btn-sm" onClick={()=>{onLogout();window.location.reload()}}>退出</button>
          </div>
        ):(
          <div style={{display:'flex',alignItems:'center',gap:8}}>
            <button className="btn btn-outline btn-sm" onClick={onLoginClick}>登录</button>
            <button className="btn btn-primary btn-sm" onClick={onRegisterClick}>免费注册</button>
          </div>
        )}
      </div>
    </div></nav>

    <section className="hero"><h1>AI<span style={{color:'#ef4444'}}>服装</span>工作室</h1><p className="hero-sub">AI 驱动的男装视觉创作平台</p></section>

    <div className="mode-cards">{MODES.map(m=>(<div key={m.key}
      className={`mode-card ${mode===m.key?'active':''}`}
      onClick={()=>{setMode(m.key);reset();}}>
      <div className="card-img">
        {m.key==='ai_generate_default'?<img src="/images/card-ai-generate.png" alt="" style={{width:'100%',height:'100%',objectFit:'cover'}}/>
        :m.key==='image_to_image_reference'?<img src="/images/card-img2img.png" alt="" style={{width:'100%',height:'100%',objectFit:'cover'}}/>
        :<div className="mock-scene">{m.key==='smart_redesign'?'✂️':'🎬'}</div>}
      </div>
      <div className="card-text"><h3>{m.title}</h3><p>{m.sub}</p></div>
    </div>))}</div>

    <div className="upload-panel-wrapper"><div className="upload-panel">
      {isAi&&<>
        <p className="panel-title">AI 生图设置</p>
        <h3 style={{fontSize:15,fontWeight:700,marginBottom:6}}>服装图 <span className="required">*</span></h3>
        <p style={{fontSize:13,color:'var(--text-muted)',marginBottom:10}}>上传需要生成的服装图片，支持多张批量生成（最多 10 张）</p>
        <MultiUploadBox files={gFiles} previews={gPrevs} onAdd={()=>gRef.current?.click()} onRemove={removeGFile} onDrop={handleFiles} max={MAX_FILES}/>
        <input ref={gRef} type="file" accept=".jpg,.jpeg,.png,.webp" multiple onChange={e=>handleFiles(e.target.files)} hidden/>
        <div style={{marginTop:24}}>
          <DropRow label="风格滤镜" single active={sF} setActive={setSF} items={isAi?STYLE_FILTERS_AI:STYLE_FILTERS_I2I}/>
          <DropRow label="生成重点" active={gF} setActive={setGF} items={isAi?GEN_FOCUS_AI:GEN_FOCUS_I2I}/>
          <DropRow label="保留内容" active={pV} setActive={setPV} items={PRESERVE_ITEMS}/>
        </div>
        <div className="tag-row" style={{marginTop:12}}><span className="tag-label">输出格式</span><div className="tag-group">
          {['jpg','png','webp'].map(f=><button key={f} className={`tag-btn ${outFmt===f?'active':''}`} onClick={()=>setOutFmt(f)} type="button">{f.toUpperCase()}</button>)}
        </div></div>
        <PromptBox title="AI 生图补充要求" val={prompt} onChange={setPrompt} ph="例如：生成一张干净高级的男装电商模特图，背景简洁，光线自然，突出衣服版型和面料质感。" hint="未填写时，系统将自动根据服装图和已选风格滤镜生成默认电商展示图。"/>
      </>}

      {isI2i&&<>
        <p className="panel-title">图生图设置</p>
        <div className="dual-upload">
          <div>
            <h3 style={{fontSize:15,fontWeight:700,marginBottom:6}}>服装图 <span className="required">*</span></h3>
            <p style={{fontSize:13,color:'var(--text-muted)',marginBottom:10}}>上传需要生成的服装图片（支持多张）</p>
            <MultiUploadBox files={gFiles} previews={gPrevs} onAdd={()=>gRef.current?.click()} onRemove={removeGFile} onDrop={handleFiles} max={MAX_FILES}/>
            <input ref={gRef} type="file" accept=".jpg,.jpeg,.png,.webp" multiple onChange={e=>handleFiles(e.target.files)} hidden/>
          </div>
          <div>
            <h3 style={{fontSize:15,fontWeight:700,marginBottom:6}}>参考图 <span className="required">*</span></h3>
            <p style={{fontSize:13,color:'var(--text-muted)',marginBottom:10}}>上传参考的模特、姿势、场景或风格图</p>
            <UploadBox preview={rPrev} file={rFile} onUp={()=>rRef.current?.click()} onRm={removeRef} onDrop={handleRefFile}/>
            <input ref={rRef} type="file" accept=".jpg,.jpeg,.png,.webp" onChange={e=>handleRefFile(e.target.files[0])} hidden/>
          </div>
        </div>
        <div style={{marginTop:24}}>
          <DropRow label="参考图作用" active={refU} setActive={setRefU} items={REF_USAGE}/>
          <DropRow label="风格滤镜" single active={styleF2} setActive={setStyleF2} items={STYLE_FILTERS_I2I}/>
          <DropRow label="生成重点" active={genF2} setActive={setGenF2} items={GEN_FOCUS_I2I}/>
          <DropRow label="保留内容" active={preserve2} setActive={setPreserve2} items={PRESERVE_ITEMS}/>
        </div>
        <div className="tag-row" style={{marginTop:12}}><span className="tag-label">输出格式</span><div className="tag-group">
          {['jpg','png','webp'].map(f=><button key={f} className={`tag-btn ${outFmt===f?'active':''}`} onClick={()=>setOutFmt(f)} type="button">{f.toUpperCase()}</button>)}
        </div></div>
        <PromptBox title="图生图补充要求" val={prompt} onChange={setPrompt} ph="例如：参考右侧图片的模特姿势、构图和光影，将左侧服装生成真实男模上身图。" hint="未填写时，系统将自动根据服装图、参考图和已选风格滤镜生成默认结果。"/>
      </>}

      {mode==='smart_redesign'&&<>
        <p className="panel-title">智能改款设置</p>
        <h3 style={{fontSize:15,fontWeight:700,marginBottom:10}}>服装图 <span className="required">*</span> <span style={{fontSize:13,fontWeight:400,color:'var(--text-muted)',marginLeft:8}}>上传需要改款的服装图片（支持多张）</span></h3>
        <MultiUploadBox files={gFiles} previews={gPrevs} onAdd={()=>gRef.current?.click()} onRemove={removeGFile} onDrop={handleFiles} max={MAX_FILES}/>
        <input ref={gRef} type="file" accept=".jpg,.jpeg,.png,.webp" multiple onChange={e=>handleFiles(e.target.files)} hidden/>
        <div className="form-section">
          <div className="form-grid-2">
            <div className="form-group">
              <label style={{fontSize:13,fontWeight:600,marginBottom:6,display:'block',color:'var(--text-secondary)'}}>服装类别</label>
              <select className="styled-select" value={restyleGarment} onChange={e=>setRestyleGarment(e.target.value)}>
                {GARMENT_TYPES.map(g=><option key={g} value={g}>{GARMENT_LABELS[g]}</option>)}
              </select>
            </div>
            <div className="form-group">
              <label style={{fontSize:13,fontWeight:600,marginBottom:6,display:'block',color:'var(--text-secondary)'}}>改款类型</label>
              <select className="styled-select" value={restyleType} onChange={e=>{setRestyleType(e.target.value);setRestyleColor('');}}>
                {RESTYLE_TYPES.map(r=><option key={r.key} value={r.key}>{r.label}</option>)}
              </select>
            </div>
          </div>
          <div style={{marginTop:14}}>{(RESTYLE_TARGET_CONFIG[restyleType]?.items?.length > 0) && <TagRow label={RESTYLE_TARGET_CONFIG[restyleType]?.label || '目标方向'} single active={restyleColor} setActive={setRestyleColor} items={RESTYLE_TARGET_CONFIG[restyleType]?.items || []}/>}</div>
        </div>
        <PromptBox title="目标改动描述" val={restyleStyle} onChange={setRestyleStyle} ph="例如：改为轻薄春夏休闲款，保留原有版型和 logo" hint="描述想要的改款方向，越详细越好"/>
      </>}
      {mode==='model_video'&&<>
        <p className="panel-title">模特视频设置</p>
        <h3 style={{fontSize:15,fontWeight:700,marginBottom:6}}>服装图 <span className="required">*</span></h3>
        <p style={{fontSize:13,color:'var(--text-muted)',marginBottom:10}}>上传需要展示的服装图片（仅支持单张）</p>
        <UploadBox preview={gPrevs[0]||null} file={gFiles[0]||null} onUp={()=>gRef.current?.click()} onRm={()=>{setGFiles([]);setGPrevs([])}} onDrop={f=>{if(f){setGFiles([f]);const r=new FileReader();r.onload=ev=>setGPrevs([ev.target.result]);r.readAsDataURL(f)}}}/>
        <input ref={gRef} type="file" accept=".jpg,.jpeg,.png,.webp" onChange={e=>{const f=e.target.files[0];if(f){setGFiles([f]);const r=new FileReader();r.onload=ev=>setGPrevs([ev.target.result]);r.readAsDataURL(f)}if(gRef.current)gRef.current.value=''}} hidden/>
        <div className="form-section">
          <div className="form-grid-2">
            <div className="form-group">
              <label style={{fontSize:13,fontWeight:600,marginBottom:6,display:'block',color:'var(--text-secondary)'}}>视频类型</label>
              <select className="styled-select" value={videoType} onChange={e=>setVideoType(e.target.value)}>
                {VIDEO_TYPES.map(v=><option key={v} value={v}>{VIDEO_LABELS[v]}</option>)}
              </select>
            </div>
            <div className="form-group">
              <label style={{fontSize:13,fontWeight:600,marginBottom:6,display:'block',color:'var(--text-secondary)'}}>动作预设</label>
              <select className="styled-select" value={motionPreset} onChange={e=>setMotionPreset(e.target.value)}>
                {MOTION_PRESETS.map(m=><option key={m} value={m}>{MOTION_LABELS[m]}</option>)}
              </select>
            </div>
          </div>
          <div style={{marginTop:14}}>
            <TagRow label="宽高比" single active={aspectRatio} setActive={setAspectRatio} items={ASPECT_RATIOS}/>
          </div>
          <div style={{marginTop:10}} className="form-grid-2">
            <div className="tag-row">
              <span className="tag-label">时长（秒）</span>
              <div className="range-display" style={{flex:1}}>
                <input type="range" min={3} max={8} step={1} value={durationSec} onChange={e=>setDurationSec(Number(e.target.value))}/>
                <span className="range-value">{durationSec}s</span>
              </div>
            </div>
            <div className="tag-row">
              <span className="tag-label">帧率</span>
              <div className="tag-group">
                {FPS_OPTIONS.map(f=><button key={f} className={`tag-btn ${fps===f?'active':''}`} onClick={()=>setFps(f)} type="button">{f} fps</button>)}
              </div>
            </div>
          </div>
        </div>
        <PromptBox title="场景描述（可选）" val={videoScene} onChange={setVideoScene} ph="例如：clean ecommerce studio，自然光，白色背景" hint="描述视频场景和环境"/>
      </>}

      {error&&<div className="error-msg">{error}</div>}
      <button className="btn btn-generate" onClick={generate} disabled={btnOff} style={{marginTop:20}}>
        {status==='generating'?<><span className="spinner" style={{marginRight:8}}></span>生成中...</>:btnTxt}
      </button>
      {status==='generating'&&<div className="progress-bar-wrap"><div className="progress-bar-fill progress-indeterminate" style={{width:'40%'}}></div></div>}
      {status==='generating'&&<p style={{textAlign:'center',fontSize:13,color:'var(--text-muted)',marginTop:8}}>{genMsg}</p>}

      {status==='success'&&result&&(result.job_id?(
        <JobStatusCard result={result} onReset={reset} />
      ):result.multi&&result.tasks?(
        <MultiTaskStatusCard tasks={result.tasks} mode={result.mode} onReset={reset} />
      ):result.multi&&result.jobs?(
        <MultiJobStatusCard jobs={result.jobs} mode={result.mode} onReset={reset} />
      ):(
        <div style={{marginTop:20,padding:24,background:'#fff',borderRadius:'var(--r-lg)',boxShadow:'var(--shadow)',border:'1px solid #edf1f7',textAlign:'center',animation:'slideUp .4s ease-out'}}>
          <h3 style={{fontSize:18,fontWeight:700,marginBottom:4}}>生成结果</h3>
          <p style={{fontSize:13,color:'var(--text-muted)',marginBottom:16}}>{result.mode} · {result.output_width}×{result.output_height} · {result.output_format?.toUpperCase()}</p>
          <img src={result.output_url} alt="" style={{maxWidth:'100%',maxHeight:500,borderRadius:'var(--r)',boxShadow:'var(--shadow)'}}/>
          <div style={{marginTop:16,display:'flex',gap:8,justifyContent:'center',flexWrap:'wrap'}}>
            <button className="btn btn-primary" onClick={async()=>{try{const r=await fetch(result.output_url);const b=await r.blob();const u=URL.createObjectURL(b);const a=document.createElement('a');a.href=u;a.download=`result.${result.output_format||'jpg'}`;document.body.appendChild(a);a.click();a.remove();URL.revokeObjectURL(u)}catch(_){window.open(result.output_url)}}}>下载图片</button>
            <button className="btn btn-outline" onClick={reset}>重新生成</button>
          </div>
        </div>
      ))}
      {status==='failed'&&(
        <div className="job-status-card failed" style={{marginTop:20}}>
          <div className="status-icon">⚠️</div>
          <h3 style={{color:'#991b1b'}}>生成失败</h3>
          <p className="status-detail">{error||'请检查图片格式或稍后重试'}</p>
          <button className="btn btn-primary" onClick={generate} style={{marginTop:16}}>重新生成</button>
        </div>
      )}
    </div></div>

    <footer className="site-footer"><span>© 2026 AI<span style={{color:'#ef4444'}}>服装</span>工作室 · AI 男装视觉创作平台</span></footer>
  </>);
}

function UploadBox({ preview, file, onUp, onRm, onDrop }) {
  const [drag, setDrag] = useState(false);
  const handleDrag = (e, over) => { e.preventDefault(); e.stopPropagation(); setDrag(over); };
  const handleDrop = (e) => { e.preventDefault(); setDrag(false); const f = e.dataTransfer.files[0]; if (f && onDrop) onDrop(f); };
  if (preview&&file) return (
    <div className="upload-box-outer"><div className="upload-preview">
      <img src={preview} alt=""/>
      <div className="preview-info"><div className="preview-name">{file.name}</div><div className="preview-size">{(file.size/1024).toFixed(1)} KB</div></div>
      <button className="preview-remove" onClick={onRm} title="移除">×</button>
    </div></div>
  );
  return (
    <div className="upload-box-outer">
      <div className={`upload-box${drag?' drag-over':''}`}
        onClick={onUp}
        onDragEnter={e=>handleDrag(e,true)} onDragOver={e=>handleDrag(e,true)}
        onDragLeave={e=>handleDrag(e,false)} onDrop={handleDrop}>
        <div className="upload-icon">{drag?'📂':'📷'}</div>
        <div className="upload-label">{drag?'松开上传':'点击或拖拽上传'}</div>
        <div className="upload-hint">JPG / PNG / WebP · 最大 20MB</div>
      </div>
    </div>
  );
}

function MultiUploadBox({ files, previews, onAdd, onRemove, onDrop, max }) {
  const [drag, setDrag] = useState(false);
  const handleDrag = (e, over) => { e.preventDefault(); e.stopPropagation(); setDrag(over); };
  const handleDrop = (e) => { e.preventDefault(); setDrag(false); if (e.dataTransfer.files.length && onDrop) onDrop(e.dataTransfer.files); };
  return (
    <div className="upload-box-outer">
      {files.length > 0 && (
        <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fill, minmax(100px, 1fr))',gap:8,marginBottom:10}}>
          {files.map((f, i) => (
            <div key={i} style={{position:'relative',borderRadius:8,overflow:'hidden',border:'1px solid #e5e7eb',aspectRatio:'3/4',background:'#f9fafb'}}>
              {previews[i] && <img src={previews[i]} alt="" style={{width:'100%',height:'100%',objectFit:'cover'}}/>}
              <button onClick={()=>onRemove(i)} style={{position:'absolute',top:4,right:4,width:20,height:20,borderRadius:'50%',background:'rgba(0,0,0,0.6)',color:'#fff',border:'none',cursor:'pointer',fontSize:12,lineHeight:'20px',textAlign:'center',padding:0}}>×</button>
              <div style={{position:'absolute',bottom:0,left:0,right:0,background:'rgba(0,0,0,0.5)',color:'#fff',fontSize:10,padding:'2px 4px',overflow:'hidden',textOverflow:'ellipsis',whiteSpace:'nowrap'}}>{f.name}</div>
            </div>
          ))}
        </div>
      )}
      {files.length < max && (
        <div className={`upload-box${drag?' drag-over':''}`} style={{padding:'16px 20px',minHeight:files.length>0?60:undefined}}
          onClick={onAdd}
          onDragEnter={e=>handleDrag(e,true)} onDragOver={e=>handleDrag(e,true)}
          onDragLeave={e=>handleDrag(e,false)} onDrop={handleDrop}>
          <div className="upload-icon" style={{fontSize:files.length>0?20:undefined}}>{drag?'📂':'➕'}</div>
          <div className="upload-label" style={{fontSize:files.length>0?13:undefined}}>
            {files.length>0?`继续添加（已选 ${files.length}/${max} 张）`:'点击或拖拽上传（支持多选）'}
          </div>
          {files.length===0&&<div className="upload-hint">JPG / PNG / WebP · 最大 20MB · 最多 {max} 张</div>}
        </div>
      )}
      {files.length >= max && <p style={{fontSize:12,color:'var(--text-muted)',textAlign:'center',marginTop:4}}>已达上限 {max} 张</p>}
    </div>
  );
}

function PromptBox({title,val,onChange,ph,hint}) {
  return (<div className="prompt-section"><h3>{title}</h3>
    <textarea className="prompt-textarea" value={val} onChange={e=>onChange(e.target.value)} placeholder={ph} rows={3}/>
    <p className="prompt-hint">{val?`已输入 ${val.length} 字`:hint}</p></div>);
}

function DropRow({label,items,active,setActive,single}) {
  const [open,setOpen]=useState(false);
  const isA = item => single?active===item:active.includes(item);
  const h = item => { if(single){setActive(item);setOpen(false)} else setActive(active.includes(item)?active.filter(v=>v!==item):[...active,item]); };
  const display = single ? (active||'请选择') : (active.length?`已选 ${active.length} 项`:'请选择');
  return (<div className="tag-row" style={{position:'relative'}}>
    <span className="tag-label">{label}</span>
    <div className="dropdown-wrap">
      <button className="dropdown-btn" onClick={()=>setOpen(!open)} type="button">
        <span className={active&&active.length?'':'dropdown-placeholder'}>{display}</span>
        <span className="dropdown-arrow" style={{transform:open?'rotate(180deg)':'',transition:'transform .2s'}}>▾</span>
      </button>
      {open&&<>
        <div className="dropdown-backdrop" onClick={()=>setOpen(false)}/>
        <div className="dropdown-panel">
          {items.map(item=>(<button key={item}
            className={`dropdown-item ${isA(item)?'checked':''}`}
            onClick={()=>h(item)} type="button">
            {!single&&<span className="dropdown-check">{isA(item)?'✓':''}</span>}
            {item}
          </button>))}
        </div>
      </>}
    </div>
  </div>);
}

function MultiTaskStatusCard({ tasks, mode, onReset }) {
  const [taskStates, setTaskStates] = useState(() =>
    tasks.map(t => t.error ? { ...t, status: 'failed' } : { ...t, status: 'pending', output_url: null })
  );

  useEffect(() => {
    const pending = taskStates.filter(t => t.task_id && t.status !== 'success' && t.status !== 'failed');
    if (pending.length === 0) return;
    const timer = setInterval(async () => {
      const updates = [...taskStates];
      let changed = false;
      for (let i = 0; i < updates.length; i++) {
        const t = updates[i];
        if (!t.task_id || t.status === 'success' || t.status === 'failed') continue;
        try {
          const res = await fetch(`/api/ai-image/tasks/${t.task_id}/status`);
          const data = await res.json();
          if (data.success && data.data) {
            if (data.data.status === 'success') { updates[i] = { ...t, status: 'success', output_url: data.data.output_url, output_width: data.data.output_width, output_height: data.data.output_height, output_format: data.data.output_format }; changed = true; }
            else if (data.data.status === 'failed') { updates[i] = { ...t, status: 'failed', error: data.data.error_message || '生成失败' }; changed = true; }
          }
        } catch (_) {}
      }
      if (changed) setTaskStates(updates);
    }, 2000);
    return () => clearInterval(timer);
  }, [taskStates]);

  const doneCount = taskStates.filter(t => t.status === 'success').length;
  const failCount = taskStates.filter(t => t.status === 'failed').length;
  const total = taskStates.length;
  const allDone = doneCount + failCount === total;

  const downloadImage = async (url, idx) => {
    try { const r = await fetch(url); const b = await r.blob(); const u = URL.createObjectURL(b); const a = document.createElement('a'); a.href = u; a.download = `result_${idx}.jpg`; document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(u); } catch (_) { window.open(url); }
  };
  const downloadAll = () => { taskStates.filter(t=>t.output_url).forEach((t,i)=>downloadImage(t.output_url, i+1)); };

  return (
    <div style={{marginTop:20,padding:24,background:'#fff',borderRadius:'var(--r-lg)',boxShadow:'var(--shadow)',border:'1px solid #edf1f7'}}>
      <div style={{textAlign:'center',marginBottom:16}}>
        <h3 style={{fontSize:18,fontWeight:700}}>{mode} · 批量生成</h3>
        <p style={{fontSize:13,color:'var(--text-muted)',marginTop:4}}>
          {allDone ? `全部完成：${doneCount} 成功，${failCount} 失败` : `处理中 ${doneCount}/${total} 完成`}
        </p>
        {!allDone && <div className="progress-bar-wrap" style={{maxWidth:300,margin:'12px auto 0'}}><div className="progress-bar-fill" style={{width:`${(doneCount+failCount)/total*100}%`,transition:'width .3s'}}></div></div>}
      </div>
      <div style={{display:'grid',gridTemplateColumns:`repeat(auto-fill, minmax(180px, 1fr))`,gap:12}}>
        {taskStates.map((t, i) => (
          <div key={i} style={{background:'#f9fafb',borderRadius:8,overflow:'hidden',border:'1px solid #e5e7eb'}}>
            {t.status==='success'&&t.output_url ? (
              <img src={t.output_url} alt={`结果 ${i+1}`} style={{width:'100%',aspectRatio:'3/4',objectFit:'cover'}} />
            ) : (
              <div style={{width:'100%',aspectRatio:'3/4',display:'flex',alignItems:'center',justifyContent:'center',flexDirection:'column',gap:4}}>
                {t.status==='failed' ? <><span style={{fontSize:24}}>⚠️</span><span style={{fontSize:11,color:'#dc2626',padding:'0 8px',textAlign:'center'}}>{t.error||'失败'}</span></> : <><span className="spinner"></span><span style={{fontSize:11,color:'var(--text-muted)'}}>生成中...</span></>}
              </div>
            )}
            <div style={{padding:'6px 8px',fontSize:11,color:'var(--text-muted)',overflow:'hidden',textOverflow:'ellipsis',whiteSpace:'nowrap',display:'flex',justifyContent:'space-between',alignItems:'center'}}>
              <span>{t.fileName||`图片 ${i+1}`}</span>
              {t.output_url && <button className="btn btn-outline" style={{fontSize:10,padding:'2px 8px',lineHeight:'18px'}} onClick={()=>downloadImage(t.output_url, i+1)}>下载</button>}
            </div>
          </div>
        ))}
      </div>
      {allDone && (
        <div style={{display:'flex',gap:8,justifyContent:'center',marginTop:16,flexWrap:'wrap'}}>
          {doneCount > 1 && <button className="btn btn-primary" onClick={downloadAll}>批量下载全部</button>}
          <button className="btn btn-outline" onClick={onReset}>重新创建</button>
        </div>
      )}
    </div>
  );
}

function MultiJobStatusCard({ jobs, mode, onReset }) {
  const [jobStates, setJobStates] = useState(() =>
    jobs.map(j => j.error ? { ...j, done: true, failed: true } : { ...j, done: false, failed: false, results: [] })
  );

  useEffect(() => {
    const pending = jobStates.filter(j => !j.done && j.job_id);
    if (pending.length === 0) return;
    const t = api.getToken();
    const timer = setInterval(async () => {
      const updates = [...jobStates];
      let changed = false;
      for (let i = 0; i < updates.length; i++) {
        const j = updates[i];
        if (j.done || !j.job_id) continue;
        try {
          const res = await fetch(`/api/user/restyle/jobs/${j.job_id}`, { headers: t ? { Authorization: `Bearer ${t}` } : {} });
          const data = await res.json();
          if (data.success && data.data) {
            if (data.data.status === 'succeeded') { updates[i] = { ...j, done: true, failed: false, results: data.data.results || [] }; changed = true; }
            else if (data.data.status === 'failed' || data.data.status === 'cancelled') { updates[i] = { ...j, done: true, failed: true, error: data.data.error_message || '任务失败' }; changed = true; }
          }
        } catch (_) {}
      }
      if (changed) setJobStates(updates);
    }, 2000);
    return () => clearInterval(timer);
  }, [jobStates]);

  const doneCount = jobStates.filter(j => j.done).length;
  const failCount = jobStates.filter(j => j.failed).length;
  const total = jobStates.length;
  const allDone = doneCount === total;

  const downloadImage = async (url, name) => {
    try { const r = await fetch(url); const b = await r.blob(); const u = URL.createObjectURL(b); const a = document.createElement('a'); a.href = u; a.download = name; document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(u); } catch (_) { window.open(url); }
  };

  return (
    <div style={{marginTop:20,padding:24,background:'#fff',borderRadius:'var(--r-lg)',boxShadow:'var(--shadow)',border:'1px solid #edf1f7'}}>
      <div style={{textAlign:'center',marginBottom:16}}>
        <h3 style={{fontSize:18,fontWeight:700}}>{mode} · 批量任务</h3>
        <p style={{fontSize:13,color:'var(--text-muted)',marginTop:4}}>
          {allDone ? `全部完成：${doneCount-failCount} 成功，${failCount} 失败` : `处理中 ${doneCount}/${total} 完成`}
        </p>
        {!allDone && <div className="progress-bar-wrap" style={{maxWidth:300,margin:'12px auto 0'}}><div className="progress-bar-fill" style={{width:`${doneCount/total*100}%`,transition:'width .3s'}}></div></div>}
      </div>
      {jobStates.map((j, ji) => (
        <div key={ji} style={{marginBottom:16,padding:12,background:'#f9fafb',borderRadius:8,border:'1px solid #e5e7eb'}}>
          <div style={{fontSize:13,fontWeight:600,marginBottom:8}}>{j.fileName||`任务 ${ji+1}`} {j.done?(j.failed?'⚠️ 失败':'✅ 完成'):'⏳ 处理中'}</div>
          {j.failed && <p style={{fontSize:12,color:'#dc2626'}}>{j.error}</p>}
          {j.done && !j.failed && j.results.length > 0 && (
            <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fill, minmax(120px, 1fr))',gap:8}}>
              {j.results.map((r, ri) => (
                <div key={ri} style={{borderRadius:6,overflow:'hidden',border:'1px solid #e5e7eb'}}>
                  {r.preview_url ? <img src={r.preview_url} alt="" style={{width:'100%',aspectRatio:'3/4',objectFit:'cover'}}/> : <div style={{width:'100%',aspectRatio:'3/4',background:'#eee'}}/>}
                  <div style={{padding:4,textAlign:'center'}}>
                    <button className="btn btn-outline" style={{fontSize:10,padding:'2px 6px'}} onClick={()=>downloadImage(r.preview_url||r.download_url, `restyle_${ji+1}_${ri+1}.jpg`)}>下载</button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      ))}
      {allDone && <div style={{textAlign:'center',marginTop:12}}><button className="btn btn-outline" onClick={onReset}>重新创建</button></div>}
    </div>
  );
}

function JobStatusCard({ result, onReset }) {
  const [jobStatus, setJobStatus] = useState(result.status);
  const [jobData, setJobData] = useState(null);
  const [pollCount, setPollCount] = useState(0);
  const [resolvedUrls, setResolvedUrls] = useState({});

  const apiUrl = result.mode === '智能改款'
    ? `/api/user/restyle/jobs/${result.job_id}`
    : `/api/user/model-videos/jobs/${result.job_id}`;

  useEffect(() => {
    if (jobStatus === 'succeeded' || jobStatus === 'failed' || jobStatus === 'cancelled') return;
    const t = api.getToken();
    const timer = setInterval(async () => {
      try {
        const res = await fetch(apiUrl, { headers: t ? { Authorization: `Bearer ${t}` } : {} });
        const data = await res.json();
        if (data.success) {
          setJobStatus(data.data.status);
          setJobData(data.data);
          setPollCount(c => c + 1);
        }
      } catch (_) {}
    }, 2000);
    return () => clearInterval(timer);
  }, [jobStatus, apiUrl]);

  useEffect(() => {
    if (jobStatus !== 'succeeded' || !jobData) return;
    const urls = {};
    const items = jobData.results || [];
    items.forEach((r, i) => { if (r.preview_url) urls[`preview_${i}`] = r.preview_url; });
    const vUrl = jobData.result?.video_url;
    if (vUrl) urls['video'] = vUrl;
    setResolvedUrls(urls);
  }, [jobStatus, jobData]);

  const done = jobStatus === 'succeeded';
  const failed = jobStatus === 'failed' || jobStatus === 'cancelled';
  const processing = !done && !failed;

  const downloadImage = async (url, idx) => {
    try {
      const r = await fetch(url); const b = await r.blob();
      const u = URL.createObjectURL(b);
      const a = document.createElement('a'); a.href = u; a.download = `restyle_${idx}.jpg`;
      document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(u);
    } catch (_) { window.open(url); }
  };

  const results = jobData?.results || [];
  const videoResult = jobData?.result || null;

  return (
    <div className={`job-status-card${failed?' failed':''}`} style={{marginTop:20}}>
      <div className="status-icon">{done?'🎉':failed?'⚠️':'⏳'}</div>
      <h3 style={{color:done?'#065f46':failed?'#991b1b':'#1e40af'}}>
        {done?'任务完成':failed?'任务失败':'处理中…'}
      </h3>
      {processing&&<div className="progress-bar-wrap" style={{maxWidth:240,margin:'12px auto 0'}}><div className="progress-bar-fill progress-indeterminate" style={{width:'40%'}}></div></div>}
      {processing&&<p className="status-detail">{result.message||`${result.mode}任务已提交，正在后台处理`}</p>}
      {failed&&<p className="status-detail" style={{color:'#dc2626'}}>{jobData?.error_message||'任务处理失败'}</p>}
      <p className="job-id">任务 ID: {result.job_id} · 状态: {jobStatus}</p>
      {processing&&<p style={{fontSize:12,color:'#9ca3af',marginTop:8}}>每 2 秒自动刷新 · 已刷新 {pollCount} 次</p>}

      {done && results.length > 0 && (
        <div style={{marginTop:16}}>
          <div style={{display:'grid',gridTemplateColumns:`repeat(auto-fill, minmax(${results.length===1?'300px':'180px'}, 1fr))`,gap:12,marginTop:12}}>
            {results.map((r, i) => (
              <div key={r.result_id||i} style={{background:'#f9fafb',borderRadius:8,overflow:'hidden',border:'1px solid #e5e7eb'}}>
                {resolvedUrls[`preview_${i}`] ? (
                  <img src={resolvedUrls[`preview_${i}`]} alt={`结果 ${i+1}`} style={{width:'100%',aspectRatio:'3/4',objectFit:'cover'}} />
                ) : (
                  <div style={{width:'100%',aspectRatio:'3/4',display:'flex',alignItems:'center',justifyContent:'center',color:'var(--text-muted)',fontSize:13}}>加载中...</div>
                )}
                <div style={{padding:'8px 10px',display:'flex',gap:6}}>
                  <button className="btn btn-outline btn-sm" style={{flex:1,fontSize:11}} onClick={()=>downloadImage(resolvedUrls[`preview_${i}`]||r.download_url||r.preview_url, i+1)}>下载</button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {done && resolvedUrls['video'] && (
        <div style={{marginTop:16,textAlign:'center'}}>
          <video src={resolvedUrls['video']} controls style={{maxWidth:'100%',maxHeight:400,borderRadius:8}} />
          <div style={{marginTop:8}}>
            <button className="btn btn-primary btn-sm" onClick={()=>downloadImage(resolvedUrls['video'], 'video')}>下载视频</button>
          </div>
        </div>
      )}

      <div style={{display:'flex',gap:8,justifyContent:'center',marginTop:16,flexWrap:'wrap'}}>
        <button className="btn btn-outline btn-sm" onClick={onReset}>重新创建</button>
      </div>
    </div>
  );
}

function TagRow({label,items,active,setActive,single}) {
  const isA = item => single?active===item:active.includes(item);
  const h = item => { if(single)setActive(item); else setActive(active.includes(item)?active.filter(v=>v!==item):[...active,item]); };
  return (<div className="tag-row"><span className="tag-label">{label}</span><div className="tag-group">
    {items.map(item=><button key={item} className={`tag-btn ${isA(item)?'active':''}`} onClick={()=>h(item)} type="button">{item}</button>)}
  </div></div>);
}
