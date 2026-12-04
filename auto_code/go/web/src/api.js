const BASE = 'http://127.0.0.1:8072';

async function request(path, options = {}) {
  const res = await fetch(BASE + path, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  let body = null;
  try {
    body = await res.json();
  } catch (e) {
    body = null;
  }
  if (!res.ok || (body && body.code !== 0)) {
    const msg = (body && body.message) || `请求失败（HTTP ${res.status}）`;
    throw new Error(msg);
  }
  return body ? body.data : null;
}

export function listUsers() {
  return request('/api/users');
}

export function getUser(id) {
  return request(`/api/users/${id}`);
}

export function createUser(payload) {
  return request('/api/users', { method: 'POST', body: JSON.stringify(payload) });
}

export function updateUser(id, payload) {
  return request(`/api/users/${id}`, { method: 'PUT', body: JSON.stringify(payload) });
}

export function deleteUser(id) {
  return request(`/api/users/${id}`, { method: 'DELETE' });
}
