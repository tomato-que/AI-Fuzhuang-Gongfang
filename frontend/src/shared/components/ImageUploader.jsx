import { useRef, useState } from 'react';

export default function ImageUploader({ onFilesChange, files = [], multiple = false, label = '上传图片' }) {
  const inputRef = useRef(null);
  const [previews, setPreviews] = useState([]);

  const addFiles = (newList) => {
    const valid = newList.filter(f =>
      ['image/jpeg','image/png','image/webp'].includes(f.type) && f.size <= 20*1024*1024
    );
    if (!valid.length) return;
    const updated = multiple ? [...files, ...valid] : [valid[0]];
    onFilesChange(updated);
    const all = multiple ? [...files, ...valid] : [valid[0]];
    const p = []; let d = 0;
    all.forEach(f => { const r = new FileReader(); r.onload = e => { p.push(e.target.result); d++; if(d===all.length) setPreviews([...p]); }; r.readAsDataURL(f); });
  };

  const remove = (i) => {
    const u = files.filter((_,j)=>j!==i);
    onFilesChange(u);
    setPreviews(p=>p.filter((_,j)=>j!==i));
    if(inputRef.current) inputRef.current.value='';
  };

  return (
    <div>
      {previews.length>0 && (
        <div className="preview-grid">
          {previews.map((s,i)=>(
            <div key={i} className="preview-item">
              <img src={s} alt=""/><button className="preview-remove" onClick={()=>remove(i)}>×</button>
              <div className="preview-name">{files[i]?.name||`#${i+1}`}</div>
            </div>
          ))}
        </div>
      )}
      <div className={`upload-zone${previews.length>0?' inline':''}`}
        onClick={()=>inputRef.current?.click()}
        onDrop={e=>{e.preventDefault();addFiles(Array.from(e.dataTransfer.files));}}
        onDragOver={e=>e.preventDefault()}>
        <div className="upload-icon">📷</div>
        <div className="upload-label">{label}</div>
        <div className="upload-hint">jpg、png、webp · 最大 20MB{multiple?' · 支持多选':''}</div>
      </div>
      <input ref={inputRef} type="file" accept=".jpg,.jpeg,.png,.webp" multiple={multiple}
        onChange={e=>addFiles(Array.from(e.target.files||[]))} style={{display:'none'}} />
    </div>
  );
}
