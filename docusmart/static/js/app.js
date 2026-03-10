// Tab switching
document.querySelectorAll('.tab-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById('tab-' + btn.dataset.tab).classList.add('active');
    if (btn.dataset.tab === 'data') loadDocuments();
  });
});

// Utility: format ISO datetime string
function formatDatetime(iso) {
  if (!iso) return '-';
  return iso.replace('T', ' ').slice(0, 19);
}

// ===================== Tab 1: Upload =====================
const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const fileList = document.getElementById('fileList');
const btnExtract = document.getElementById('btnExtract');
let selectedFiles = [];   // each entry: { id: number, file: File }
let fileIdCounter = 0;

dropZone.addEventListener('click', () => fileInput.click());
dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('drag-over'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag-over'));
dropZone.addEventListener('drop', e => {
  e.preventDefault();
  dropZone.classList.remove('drag-over');
  addFiles(Array.from(e.dataTransfer.files));
});
fileInput.addEventListener('change', () => { addFiles(Array.from(fileInput.files)); fileInput.value = ''; });

function addFiles(files) {
  const allowed = ['docx', 'xlsx', 'md', 'txt'];
  files.forEach(f => {
    const ext = f.name.split('.').pop().toLowerCase();
    if (allowed.includes(ext) && !selectedFiles.find(x => x.file.name === f.name)) {
      selectedFiles.push({ id: ++fileIdCounter, file: f });
    }
  });
  renderFileList();
}

function renderFileList() {
  fileList.innerHTML = selectedFiles.map(entry =>
    `<span class="file-tag">📄 ${entry.file.name} <span class="remove-file" data-id="${entry.id}">✕</span></span>`
  ).join('');
  fileList.querySelectorAll('.remove-file').forEach(el => {
    el.addEventListener('click', () => {
      selectedFiles = selectedFiles.filter(x => x.id !== +el.dataset.id);
      renderFileList();
    });
  });
  btnExtract.disabled = selectedFiles.length === 0;
}

document.getElementById('btnClearFiles').addEventListener('click', () => {
  selectedFiles = [];
  renderFileList();
  document.getElementById('extractResults').style.display = 'none';
});

btnExtract.addEventListener('click', async () => {
  if (!selectedFiles.length) return;
  const progressWrap = document.getElementById('uploadProgress');
  const fill = document.getElementById('progressFill');
  progressWrap.style.display = 'block';
  fill.style.width = '30%';
  btnExtract.disabled = true;

  const fd = new FormData();
  selectedFiles.forEach(entry => fd.append('files', entry.file));

  try {
    fill.style.width = '60%';
    const res = await fetch('/api/upload', { method: 'POST', body: fd });
    fill.style.width = '100%';
    const data = await res.json();
    setTimeout(() => { progressWrap.style.display = 'none'; fill.style.width = '0'; }, 600);
    renderResults(data.results || []);
  } catch (err) {
    progressWrap.style.display = 'none';
    document.getElementById('extractResults').style.display = 'block';
    document.getElementById('resultCards').innerHTML =
      `<div class="error-card">❌ 上传失败: ${err.message}</div>`;
  } finally {
    btnExtract.disabled = false;
  }
});

function renderResults(results) {
  const section = document.getElementById('extractResults');
  const cards = document.getElementById('resultCards');
  section.style.display = 'block';
  cards.innerHTML = '';

  results.forEach(r => {
    if (r.error) {
      cards.innerHTML += `<div class="error-card">❌ ${r.filename || '未知文件'}: ${r.error}</div>`;
      return;
    }
    const entities = (r.entities || []).map(e =>
      `<span class="entity-tag type-${e.type}">${e.type}: ${e.value}</span>`
    ).join('');
    const keyFields = Object.entries(r.key_fields || {}).map(([k, v]) =>
      `<div class="key-field-row"><span class="key-field-label">${k}</span><span class="key-field-value">${v}</span></div>`
    ).join('');
    cards.innerHTML += `
      <div class="result-card">
        <div class="result-card-title"><span class="file-icon">📄</span>${r.filename || '文档'}</div>
        ${entities ? `<div class="entity-list">${entities}</div>` : ''}
        ${keyFields ? `<div class="key-fields">${keyFields}</div>` : ''}
        ${r.summary ? `<div class="summary-box">📝 ${r.summary}</div>` : ''}
      </div>`;
  });
}

// ===================== Tab 2: Documents =====================
async function loadDocuments() {
  const wrap = document.getElementById('docsTable');
  wrap.innerHTML = '<p class="empty-hint">加载中...</p>';
  try {
    const res = await fetch('/api/documents');
    const data = await res.json();
    const docs = data.documents || [];
    if (!docs.length) { wrap.innerHTML = '<p class="empty-hint">暂无文档，请先上传</p>'; return; }

    let html = `<table><thead><tr><th>ID</th><th>文件名</th><th>类型</th><th>上传时间</th><th>操作</th></tr></thead><tbody>`;
    docs.forEach(d => {
      html += `<tr>
        <td>${d.id}</td>
        <td>${d.filename}</td>
        <td><span class="badge badge-${d.file_type}">${d.file_type}</span></td>
        <td>${formatDatetime(d.upload_time)}</td>
        <td>
          <button class="expand-btn" data-doc="${d.id}">查看数据</button>
          <button class="btn btn-danger btn-sm" data-del="${d.id}">删除</button>
        </td>
      </tr>
      <tr class="expanded-row" id="exp-${d.id}" style="display:none">
        <td colspan="5"><div id="exp-content-${d.id}">加载中...</div></td>
      </tr>`;
    });
    html += '</tbody></table>';
    wrap.innerHTML = html;

    wrap.querySelectorAll('.expand-btn').forEach(btn => {
      btn.addEventListener('click', () => toggleExpand(btn.dataset.doc));
    });
    wrap.querySelectorAll('[data-del]').forEach(btn => {
      btn.addEventListener('click', () => deleteDoc(btn.dataset.del));
    });
  } catch (e) {
    wrap.innerHTML = `<div class="error-card">加载失败: ${e.message}</div>`;
  }
}

async function toggleExpand(docId) {
  const row = document.getElementById(`exp-${docId}`);
  const content = document.getElementById(`exp-content-${docId}`);
  if (row.style.display === 'none') {
    row.style.display = 'table-row';
    const res = await fetch(`/api/extracted-data?doc_id=${docId}`);
    const data = await res.json();
    const rows = data.data || [];
    if (!rows.length) { content.innerHTML = '<i>无提取数据</i>'; return; }
    let t = '<table class="extracted-mini-table"><tr><th>字段名</th><th>字段值</th><th>提取时间</th></tr>';
    rows.forEach(r => {
      t += `<tr><td>${r.field_name}</td><td>${r.field_value}</td><td>${formatDatetime(r.extraction_time)}</td></tr>`;
    });
    t += '</table>';
    content.innerHTML = t;
  } else {
    row.style.display = 'none';
  }
}

async function deleteDoc(docId) {
  if (!confirm('确定删除该文档及其提取数据？')) return;
  await fetch(`/api/documents/${docId}`, { method: 'DELETE' });
  loadDocuments();
}

document.getElementById('btnRefreshDocs').addEventListener('click', loadDocuments);

// ===================== Tab 3: Fill Template =====================
const templateDropZone = document.getElementById('templateDropZone');
const templateInput = document.getElementById('templateInput');
let templateFile = null;

templateDropZone.addEventListener('click', () => templateInput.click());
templateDropZone.addEventListener('dragover', e => { e.preventDefault(); templateDropZone.classList.add('drag-over'); });
templateDropZone.addEventListener('dragleave', () => templateDropZone.classList.remove('drag-over'));
templateDropZone.addEventListener('drop', e => {
  e.preventDefault();
  templateDropZone.classList.remove('drag-over');
  if (e.dataTransfer.files[0]) setTemplateFile(e.dataTransfer.files[0]);
});
templateInput.addEventListener('change', () => { if (templateInput.files[0]) setTemplateFile(templateInput.files[0]); });

function setTemplateFile(f) {
  templateFile = f;
  document.getElementById('templateFileInfo').textContent = `已选择：${f.name}`;
  document.getElementById('btnFill').disabled = false;
}

document.getElementById('btnFill').addEventListener('click', async () => {
  if (!templateFile) return;
  const prog = document.getElementById('fillProgress');
  const fill = document.getElementById('fillProgressFill');
  const result = document.getElementById('fillResult');
  prog.style.display = 'block';
  fill.style.width = '40%';
  result.style.display = 'none';
  document.getElementById('btnFill').disabled = true;

  const fd = new FormData();
  fd.append('template', templateFile);

  try {
    fill.style.width = '80%';
    const res = await fetch('/api/fill-template', { method: 'POST', body: fd });
    fill.style.width = '100%';
    const data = await res.json();
    setTimeout(() => { prog.style.display = 'none'; fill.style.width = '0'; }, 500);
    if (data.error) {
      result.style.display = 'block';
      result.style.background = '#fef2f2';
      result.style.borderColor = '#fecaca';
      result.innerHTML = `<span style="color:#ef4444">❌ ${data.error}</span>`;
    } else {
      result.style.display = 'block';
      result.style.background = '#f0fdf4';
      result.style.borderColor = '#bbf7d0';
      result.innerHTML = `✅ 模板填写完成！<br><a href="${data.download_url}" download>⬇️ 下载填写后的文件 (${data.filename})</a>`;
    }
  } catch (e) {
    prog.style.display = 'none';
    result.style.display = 'block';
    result.style.background = '#fef2f2';
    result.style.borderColor = '#fecaca';
    result.innerHTML = `<span style="color:#ef4444">❌ 填写失败: ${e.message}</span>`;
  } finally {
    document.getElementById('btnFill').disabled = false;
  }
});

// ===================== Tab 4: Chat Query =====================
const chatWindow = document.getElementById('chatWindow');
const queryInput = document.getElementById('queryInput');
const btnQuery = document.getElementById('btnQuery');

queryInput.addEventListener('keypress', e => { if (e.key === 'Enter') btnQuery.click(); });

btnQuery.addEventListener('click', async () => {
  const q = queryInput.value.trim();
  if (!q) return;
  appendChat('user', q);
  queryInput.value = '';
  const thinkingId = appendChat('assistant', '思考中...');
  btnQuery.disabled = true;

  try {
    const res = await fetch('/api/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: q })
    });
    const data = await res.json();
    updateChat(thinkingId, data.answer || data.error || '无法获取回答');
  } catch (e) {
    updateChat(thinkingId, '请求失败: ' + e.message);
  } finally {
    btnQuery.disabled = false;
  }
});

let msgId = 0;
function appendChat(role, text) {
  const id = 'msg-' + (++msgId);
  const icon = role === 'user' ? '👤' : '🤖';
  const div = document.createElement('div');
  div.className = `chat-msg ${role}`;
  div.id = id;
  div.innerHTML = `<div class="chat-avatar">${icon}</div><div class="chat-bubble">${text}</div>`;
  chatWindow.appendChild(div);
  chatWindow.scrollTop = chatWindow.scrollHeight;
  return id;
}

function updateChat(id, text) {
  const el = document.getElementById(id);
  if (el) el.querySelector('.chat-bubble').textContent = text;
  chatWindow.scrollTop = chatWindow.scrollHeight;
}
