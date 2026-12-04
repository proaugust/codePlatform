const API = '/api/users';

const $ = (s) => document.querySelector(s);
const tbody = $('#user-tbody');
const form = $('#user-form');
const formTitle = $('#form-title');
const toast = $('#toast');
let editingId = null;

function showToast(msg, ok) {
  toast.textContent = msg;
  toast.className = 'toast show ' + (ok ? 'ok' : 'err');
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => { toast.className = 'toast'; }, 2600);
}

async function api(path, opts) {
  const res = await fetch(path, opts);
  let body = null;
  try { body = await res.json(); } catch (e) { body = null; }
  if (!res.ok || (body && body.code !== 0)) {
    const msg = (body && body.message) || ('HTTP ' + res.status);
    throw new Error(msg);
  }
  return body ? body.data : null;
}

function fmtTime(t) {
  if (!t) return '-';
  const d = new Date(t);
  if (isNaN(d.getTime())) return t;
  const p = (n) => String(n).padStart(2, '0');
  return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + ' ' +
    p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
}

function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));
}

function render(users) {
  if (!users || users.length === 0) {
    tbody.innerHTML = '<tr><td colspan="8" class="empty">暂无用户数据</td></tr>';
    return;
  }
  tbody.innerHTML = users.map((u) => {
    const status = u.status === 1
      ? '<span class="badge on">启用</span>'
      : '<span class="badge off">禁用</span>';
    return '<tr>' +
      '<td>' + esc(u.id) + '</td>' +
      '<td>' + esc(u.name) + '</td>' +
      '<td>' + esc(u.age) + '</td>' +
      '<td>' + esc(u.email || '-') + '</td>' +
      '<td>' + esc(u.phone || '-') + '</td>' +
      '<td>' + status + '</td>' +
      '<td>' + esc(fmtTime(u.created_at)) + '</td>' +
      '<td class="actions">' +
        '<button class="btn sm edit" data-id="' + esc(u.id) + '">编辑</button>' +
        '<button class="btn sm danger" data-id="' + esc(u.id) + '" data-name="' + esc(u.name) + '">删除</button>' +
      '</td>' +
    '</tr>';
  }).join('');
}

async function loadUsers() {
  try {
    const users = await api(API);
    render(users);
  } catch (e) {
    showToast('加载失败：' + e.message, false);
    tbody.innerHTML = '<tr><td colspan="8" class="empty">加载失败</td></tr>';
  }
}

function resetForm() {
  editingId = null;
  form.reset();
  $('#status').value = '1';
  formTitle.textContent = '新增用户';
  $('#submit-btn').textContent = '新增';
  $('#cancel-btn').style.display = 'none';
}

function fillForm(u) {
  editingId = u.id;
  $('#name').value = u.name || '';
  $('#age').value = u.age != null ? u.age : '';
  $('#email').value = u.email || '';
  $('#phone').value = u.phone || '';
  $('#status').value = String(u.status != null ? u.status : 1);
  formTitle.textContent = '编辑用户 #' + u.id;
  $('#submit-btn').textContent = '保存';
  $('#cancel-btn').style.display = 'inline-block';
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  const payload = {
    name: $('#name').value.trim(),
    age: parseInt($('#age').value, 10),
    email: $('#email').value.trim(),
    phone: $('#phone').value.trim(),
    status: parseInt($('#status').value, 10)
  };
  if (!payload.name) { showToast('姓名不能为空', false); return; }
  if (isNaN(payload.age)) { showToast('年龄必须为数字', false); return; }
  const opts = {
    method: editingId == null ? 'POST' : 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  };
  const url = editingId == null ? API : API + '/' + editingId;
  try {
    await api(url, opts);
    showToast(editingId == null ? '新增成功' : '更新成功', true);
    resetForm();
    loadUsers();
  } catch (err) {
    showToast('操作失败：' + err.message, false);
  }
});

$('#cancel-btn').addEventListener('click', resetForm);

$('#refresh-btn').addEventListener('click', () => { loadUsers(); showToast('已刷新', true); });

tbody.addEventListener('click', async (e) => {
  const btn = e.target.closest('button');
  if (!btn) return;
  const id = btn.getAttribute('data-id');
  if (btn.classList.contains('edit')) {
    try {
      const u = await api(API + '/' + id);
      fillForm(u);
    } catch (err) {
      showToast('获取用户失败：' + err.message, false);
    }
  } else if (btn.classList.contains('danger')) {
    const name = btn.getAttribute('data-name') || id;
    if (!confirm('确认删除用户「' + name + '」吗？此操作不可恢复。')) return;
    try {
      await api(API + '/' + id, { method: 'DELETE' });
      showToast('删除成功', true);
      if (editingId != null && String(editingId) === String(id)) resetForm();
      loadUsers();
    } catch (err) {
      showToast('删除失败：' + err.message, false);
    }
  }
});

resetForm();
loadUsers();
