const API_BASE = '';

const state = {
  users: [],
  editingId: null
};

const els = {};

function q(id) {
  return document.getElementById(id);
}

function showMessage(text, type) {
  const box = els.message;
  if (!box) return;
  if (!text) {
    box.textContent = '';
    box.className = 'message hidden';
    return;
  }
  box.textContent = text;
  box.className = 'message ' + (type || 'error');
}

async function request(path, options) {
  const opts = Object.assign({ headers: { 'Content-Type': 'application/json' } }, options || {});
  let resp;
  try {
    resp = await fetch(API_BASE + path, opts);
  } catch (e) {
    throw new Error('网络请求失败，请确认后端服务已启动');
  }
  let body = null;
  try {
    body = await resp.json();
  } catch (e) {
    body = null;
  }
  if (!resp.ok) {
    const msg = body && body.message ? body.message : '请求失败（HTTP ' + resp.status + '）';
    throw new Error(msg);
  }
  if (body && typeof body.code === 'number' && body.code !== 0) {
    throw new Error(body.message || '请求失败');
  }
  return body ? body.data : null;
}

function formatTime(v) {
  if (!v) return '-';
  const d = new Date(v);
  if (isNaN(d.getTime())) return String(v);
  const pad = (n) => String(n).padStart(2, '0');
  return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + ' ' +
    pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
}

function renderTable() {
  const tbody = els.tbody;
  tbody.innerHTML = '';
  if (!state.users.length) {
    const tr = document.createElement('tr');
    const td = document.createElement('td');
    td.colSpan = 8;
    td.className = 'empty';
    td.textContent = '暂无用户数据';
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }
  state.users.forEach((u) => {
    const tr = document.createElement('tr');
    const cells = [
      u.id,
      u.name,
      u.age,
      u.email,
      u.phone || '-',
      u.status === 1 ? '启用' : '禁用',
      formatTime(u.updated_at)
    ];
    cells.forEach((val, idx) => {
      const td = document.createElement('td');
      td.textContent = val;
      if (idx === 5) td.className = u.status === 1 ? 'status-on' : 'status-off';
      tr.appendChild(td);
    });
    const opTd = document.createElement('td');
    opTd.className = 'ops';
    const editBtn = document.createElement('button');
    editBtn.textContent = '编辑';
    editBtn.className = 'btn small';
    editBtn.addEventListener('click', () => openForm(u));
    const delBtn = document.createElement('button');
    delBtn.textContent = '删除';
    delBtn.className = 'btn small danger';
    delBtn.addEventListener('click', () => removeUser(u));
    opTd.appendChild(editBtn);
    opTd.appendChild(delBtn);
    tr.appendChild(opTd);
    tbody.appendChild(tr);
  });
}

async function loadUsers() {
  try {
    const data = await request('/api/users');
    state.users = Array.isArray(data) ? data : [];
    renderTable();
  } catch (e) {
    showMessage(e.message, 'error');
  }
}

function openForm(user) {
  state.editingId = user ? user.id : null;
  els.formTitle.textContent = user ? '编辑用户' : '新增用户';
  els.name.value = user ? user.name : '';
  els.age.value = user ? user.age : '';
  els.email.value = user ? user.email : '';
  els.phone.value = user ? (user.phone || '') : '';
  els.status.value = user ? String(user.status) : '1';
  showMessage('', '');
  els.modal.classList.remove('hidden');
}

function closeForm() {
  state.editingId = null;
  els.modal.classList.add('hidden');
}

function validateForm(payload) {
  if (!payload.name) return '姓名不能为空';
  if (payload.name.length > 50) return '姓名长度不能超过 50 个字符';
  if (payload.age === null || isNaN(payload.age)) return '年龄必须为数字';
  if (payload.age < 0 || payload.age > 150) return '年龄需在 0-150 之间';
  if (!payload.email) return '邮箱不能为空';
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(payload.email)) return '邮箱格式不正确';
  if (payload.phone && payload.phone.length > 20) return '手机号长度不能超过 20 个字符';
  return '';
}

async function submitForm(ev) {
  ev.preventDefault();
  const payload = {
    name: els.name.value.trim(),
    age: els.age.value === '' ? NaN : Number(els.age.value),
    email: els.email.value.trim(),
    phone: els.phone.value.trim(),
    status: Number(els.status.value)
  };
  const err = validateForm(payload);
  if (err) {
    showMessage(err, 'error');
    return;
  }
  try {
    if (state.editingId) {
      await request('/api/users/' + state.editingId, { method: 'PUT', body: JSON.stringify(payload) });
    } else {
      await request('/api/users', { method: 'POST', body: JSON.stringify(payload) });
    }
    closeForm();
    showMessage('保存成功', 'success');
    await loadUsers();
  } catch (e) {
    showMessage(e.message, 'error');
  }
}

async function removeUser(user) {
  if (!window.confirm('确定删除用户「' + user.name + '」吗？')) return;
  try {
    await request('/api/users/' + user.id, { method: 'DELETE' });
    showMessage('删除成功', 'success');
    await loadUsers();
  } catch (e) {
    showMessage(e.message, 'error');
  }
}

function init() {
  els.message = q('message');
  els.tbody = q('user-tbody');
  els.modal = q('modal');
  els.formTitle = q('form-title');
  els.name = q('f-name');
  els.age = q('f-age');
  els.email = q('f-email');
  els.phone = q('f-phone');
  els.status = q('f-status');

  q('btn-add').addEventListener('click', () => openForm(null));
  q('btn-refresh').addEventListener('click', () => { showMessage('', ''); loadUsers(); });
  q('btn-cancel').addEventListener('click', closeForm);
  q('user-form').addEventListener('submit', submitForm);

  loadUsers();
}

document.addEventListener('DOMContentLoaded', init);
