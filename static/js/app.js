/* ============================================================
   app.js  –  Document Intelligence System Front-end Logic
   ============================================================ */

const API = {
  listDocs: () => fetchJSON('/api/documents'),
  uploadDocs: (form) => fetchJSON('/api/documents/upload', { method: 'POST', body: form }),
  deleteDoc: (id) => fetchJSON(`/api/documents/${id}`, { method: 'DELETE' }),
  getContent: (id) => fetchJSON(`/api/documents/${id}/content`),

  extract: (id, body) => fetchJSON(`/api/extract/${id}`, { method: 'POST', body: JSON.stringify(body), headers: jsonHeaders() }),
  getExtracted: (id) => fetchJSON(`/api/extract/${id}`),
  batchExtract: (body) => fetchJSON('/api/extract/batch', { method: 'POST', body: JSON.stringify(body), headers: jsonHeaders() }),
  query: (body) => fetchJSON('/api/extract/query', { method: 'POST', body: JSON.stringify(body), headers: jsonHeaders() }),

  fillTable: (form) => fetchJSON('/api/tables/fill', { method: 'POST', body: form }),
  listTasks: () => fetchJSON('/api/tables/tasks'),
  downloadTask: (id) => `/api/tables/download/${id}`,
};

function jsonHeaders() { return { 'Content-Type': 'application/json' }; }

async function fetchJSON(url, opts = {}) {
  const resp = await fetch(url, opts);
  const data = await resp.json().catch(() => ({ error: '响应解析失败' }));
  if (!resp.ok) throw new Error(data.detail || data.error || `HTTP ${resp.status}`);
  return data;
}

/* ---- state ---- */
let documents = [];

/* ============================================================
   Tab switching
   ============================================================ */
document.querySelectorAll('.nav-tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.nav-tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
    tab.classList.add('active');
    document.getElementById(tab.dataset.tab).classList.add('active');
    if (tab.dataset.tab === 'tab-extract') refreshExtractDocList();
    if (tab.dataset.tab === 'tab-fill') refreshFillDocList();
    if (tab.dataset.tab === 'tab-qa') refreshQADocList();
  });
});

/* ============================================================
   Utility: render helpers
   ============================================================ */
function showAlert(containerId, msg, type = 'error') {
  const c = document.getElementById(containerId);
  if (!c) return;
  c.innerHTML = `<div class="alert alert-${type}">${escHtml(msg)}</div>`;
  setTimeout(() => { if (c) c.innerHTML = ''; }, 6000);
}

function showSpinner(containerId, msg = '处理中…') {
  const c = document.getElementById(containerId);
  if (c) c.innerHTML = `<div class="spinner-wrap"><div class="spinner"></div><span>${msg}</span></div>`;
}

function clearEl(id) { const el = document.getElementById(id); if (el) el.innerHTML = ''; }

function escHtml(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function formatSize(bytes) {
  if (bytes < 1024) return bytes + ' B';
  if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB';
  return (bytes / 1048576).toFixed(1) + ' MB';
}

function formatDate(iso) {
  if (!iso) return '-';
  return new Date(iso).toLocaleString('zh-CN', { hour12: false });
}

function fileTypeBadge(type) {
  const map = { docx: 'badge-blue', xlsx: 'badge-green', md: 'badge-orange', txt: 'badge-gray' };
  return `<span class="badge ${map[type] || 'badge-gray'}">${type.toUpperCase()}</span>`;
}

function statusBadge(status) {
  const map = { uploaded: ['badge-blue', '已上传'], extracted: ['badge-green', '已提取'], processing: ['badge-orange', '处理中'], failed: ['badge-red', '失败'], completed: ['badge-green', '已完成'] };
  const [cls, label] = map[status] || ['badge-gray', status];
  return `<span class="badge ${cls}">${label}</span>`;
}

/* ============================================================
   MODULE 1 — 文档库
   ============================================================ */
const uploadZone = document.getElementById('upload-zone');
const fileInput = document.getElementById('file-input');

uploadZone.addEventListener('click', () => fileInput.click());
uploadZone.addEventListener('dragover', e => { e.preventDefault(); uploadZone.classList.add('dragover'); });
uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('dragover'));
uploadZone.addEventListener('drop', e => {
  e.preventDefault();
  uploadZone.classList.remove('dragover');
  handleUpload(e.dataTransfer.files);
});
fileInput.addEventListener('change', () => handleUpload(fileInput.files));

async function handleUpload(files) {
  if (!files || files.length === 0) return;
  const form = new FormData();
  for (const f of files) form.append('files', f);
  showSpinner('upload-status', '上传中…');
  try {
    const data = await API.uploadDocs(form);
    const ok = data.results.filter(r => !r.error);
    const fail = data.results.filter(r => r.error);
    let msg = `上传成功 ${ok.length} 个文件`;
    if (fail.length) msg += `，${fail.length} 个失败：${fail.map(f => escHtml(f.filename) + '(' + escHtml(f.error) + ')').join('，')}`;
    document.getElementById('upload-status').innerHTML =
      `<div class="alert alert-${fail.length ? 'info' : 'success'}">${escHtml(msg)}</div>`;
    fileInput.value = '';
    await loadDocuments();
  } catch (e) {
    document.getElementById('upload-status').innerHTML =
      `<div class="alert alert-error">上传失败：${escHtml(e.message)}</div>`;
  }
}

async function loadDocuments() {
  try {
    documents = await API.listDocs();
    renderDocTable();
    refreshExtractDocList();
    refreshFillDocList();
    refreshQADocList();
  } catch (e) {
    documents = [];
    renderDocTable();
  }
}

function renderDocTable() {
  const tbody = document.getElementById('doc-table-body');
  if (!documents || documents.length === 0) {
    tbody.innerHTML = '<tr class="no-data"><td colspan="6">暂无文档，请上传</td></tr>';
    return;
  }
  tbody.innerHTML = documents.map(d => `
    <tr>
      <td>${escHtml(d.filename)}</td>
      <td>${fileTypeBadge(d.file_type)}</td>
      <td class="file-size">${formatSize(d.file_size)}</td>
      <td>${formatDate(d.upload_time)}</td>
      <td>${statusBadge(d.status)}</td>
      <td>
        <button class="btn btn-danger btn-sm" onclick="deleteDoc(${d.id})">删除</button>
      </td>
    </tr>`).join('');
}

async function deleteDoc(id) {
  if (!confirm('确认删除该文档？')) return;
  try {
    await API.deleteDoc(id);
    await loadDocuments();
  } catch (e) {
    alert('删除失败：' + e.message);
  }
}

/* ============================================================
   Shared: render checkbox doc list
   ============================================================ */
function renderCheckList(containerId, prefix) {
  const c = document.getElementById(containerId);
  if (!documents || documents.length === 0) {
    c.innerHTML = '<div style="padding:10px;color:#8d9aaa;font-size:.88rem;">请先在「文档库」中上传文档</div>';
    return;
  }
  c.innerHTML = documents.map(d => `
    <label class="check-item">
      <input type="checkbox" name="${prefix}_doc" value="${d.id}">
      <span>${escHtml(d.filename)}</span>
      ${fileTypeBadge(d.file_type)}
      ${statusBadge(d.status)}
    </label>`).join('');
}

function getCheckedIds(prefix) {
  return Array.from(document.querySelectorAll(`input[name="${prefix}_doc"]:checked`)).map(el => parseInt(el.value));
}

function refreshExtractDocList() { renderCheckList('extract-doc-list', 'extract'); }
function refreshFillDocList() { renderCheckList('fill-doc-list', 'fill'); }
function refreshQADocList() {
  const c = document.getElementById('qa-doc-select');
  if (!documents || documents.length === 0) {
    c.innerHTML = '<option value="">— 请先上传文档 —</option>';
    return;
  }
  c.innerHTML = '<option value="">— 选择文档（可不选，表示全部）—</option>' +
    documents.map(d => `<option value="${d.id}">${escHtml(d.filename)} [${d.file_type.toUpperCase()}]</option>`).join('');
}

/* ============================================================
   MODULE 2 — 信息提取
   ============================================================ */
document.getElementById('btn-extract').addEventListener('click', doExtract);

async function doExtract() {
  const ids = getCheckedIds('extract');
  if (ids.length === 0) { showAlert('extract-status', '请至少选择一个文档'); return; }

  const fieldsRaw = document.getElementById('extract-fields').value.trim();
  const fields = fieldsRaw ? fieldsRaw.split(/[,，\n]+/).map(s => s.trim()).filter(Boolean) : null;
  const prompt = document.getElementById('extract-prompt').value.trim() || null;

  const btn = document.getElementById('btn-extract');
  btn.disabled = true;
  showSpinner('extract-status', '正在提取信息，请稍候…');
  clearEl('extract-result');

  try {
    let allData = [];
    if (ids.length === 1) {
      const resp = await API.extract(ids[0], { fields, prompt });
      allData = (resp.data || []).map(r => ({ ...r, doc_id: ids[0] }));
    } else {
      const resp = await API.batchExtract({ doc_ids: ids, fields, prompt });
      for (const r of (resp.results || [])) {
        if (r.error) continue;
        for (const item of (r.data || [])) allData.push({ ...item, doc_id: r.doc_id, filename: r.filename });
      }
    }

    clearEl('extract-status');
    renderExtractResult(allData);
    await loadDocuments();
  } catch (e) {
    showAlert('extract-status', '提取失败：' + e.message);
  } finally {
    btn.disabled = false;
  }
}

function renderExtractResult(data) {
  const el = document.getElementById('extract-result');
  if (!data || data.length === 0) {
    el.innerHTML = '<div class="alert alert-info">未提取到信息，请检查文档内容或调整提示词。</div>';
    return;
  }
  el.innerHTML = `
    <table class="data-table">
      <thead><tr><th>字段名</th><th>提取值</th><th>置信度</th>${data[0].filename ? '<th>来源文档</th>' : ''}</tr></thead>
      <tbody>
        ${data.map(r => `
          <tr>
            <td><strong>${escHtml(r.field_name)}</strong></td>
            <td>${escHtml(r.field_value || '-')}</td>
            <td>${((r.confidence || 1) * 100).toFixed(0)}%</td>
            ${r.filename ? `<td class="source-file">${escHtml(r.filename)}</td>` : ''}
          </tr>`).join('')}
      </tbody>
    </table>`;
}

/* ============================================================
   MODULE 3 — 表格填写
   ============================================================ */
const fillTemplateInput = document.getElementById('fill-template-input');
document.getElementById('fill-template-zone').addEventListener('click', () => fillTemplateInput.click());
fillTemplateInput.addEventListener('change', () => {
  const f = fillTemplateInput.files[0];
  document.getElementById('fill-template-name').textContent = f ? f.name : '未选择文件';
});

document.getElementById('btn-fill').addEventListener('click', doFill);

async function doFill() {
  const ids = getCheckedIds('fill');
  if (ids.length === 0) { showAlert('fill-status', '请至少选择一个数据来源文档'); return; }
  if (!fillTemplateInput.files[0]) { showAlert('fill-status', '请选择模板文件'); return; }

  const form = new FormData();
  form.append('template', fillTemplateInput.files[0]);
  form.append('doc_ids', JSON.stringify(ids));
  const instructions = document.getElementById('fill-instructions').value.trim();
  if (instructions) form.append('instructions', instructions);

  const btn = document.getElementById('btn-fill');
  btn.disabled = true;
  showSpinner('fill-status', '正在填写模板，请稍候…');
  clearEl('fill-result');

  try {
    const resp = await API.fillTable(form);
    clearEl('fill-status');
    document.getElementById('fill-result').innerHTML = `
      <div class="alert alert-success">填写完成！任务 ID: ${resp.task_id}</div>
      <a href="${API.downloadTask(resp.task_id)}" class="btn btn-success" download>
        ⬇ 下载填写结果
      </a>`;
    await loadTasks();
  } catch (e) {
    showAlert('fill-status', '填写失败：' + e.message);
  } finally {
    btn.disabled = false;
  }
}

async function loadTasks() {
  try {
    const tasks = await API.listTasks();
    const el = document.getElementById('fill-tasks');
    if (!tasks || tasks.length === 0) { el.innerHTML = ''; return; }
    el.innerHTML = `
      <table class="data-table" style="margin-top:16px">
        <thead><tr><th>ID</th><th>模板名</th><th>状态</th><th>创建时间</th><th>操作</th></tr></thead>
        <tbody>
          ${tasks.map(t => `
            <tr>
              <td>${t.id}</td>
              <td>${escHtml(t.template_name)}</td>
              <td>${statusBadge(t.status)}</td>
              <td>${formatDate(t.created_time)}</td>
              <td>${t.has_output ? `<a href="${API.downloadTask(t.id)}" class="btn btn-primary btn-sm" download>下载</a>` : '-'}</td>
            </tr>`).join('')}
        </tbody>
      </table>`;
  } catch (_) {}
}

/* ============================================================
   MODULE 4 — 智能问答
   ============================================================ */
document.getElementById('btn-qa').addEventListener('click', doQA);

async function doQA() {
  const instruction = document.getElementById('qa-instruction').value.trim();
  if (!instruction) { showAlert('qa-status', '请输入指令或问题'); return; }

  const selDoc = document.getElementById('qa-doc-select').value;
  const docIds = selDoc ? [parseInt(selDoc)] : null;

  const btn = document.getElementById('btn-qa');
  btn.disabled = true;
  showSpinner('qa-status', '正在处理，请稍候…');
  clearEl('qa-result');

  try {
    const resp = await API.query({ query: instruction, doc_ids: docIds });
    clearEl('qa-status');
    document.getElementById('qa-result').innerHTML = `<div class="result-box">${escHtml(resp.answer)}</div>`;
  } catch (e) {
    showAlert('qa-status', '处理失败：' + e.message);
  } finally {
    btn.disabled = false;
  }
}

/* ============================================================
   Init
   ============================================================ */
(async () => {
  await loadDocuments();
  await loadTasks();
})();
