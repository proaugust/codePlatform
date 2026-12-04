<template>
  <div class="user-list">
    <div class="toolbar">
      <h2>用户列表</h2>
      <button class="btn primary" @click="openCreate">新增用户</button>
    </div>

    <p v-if="error" class="error">{{ error }}</p>

    <table class="table">
      <thead>
        <tr>
          <th>ID</th>
          <th>姓名</th>
          <th>年龄</th>
          <th>邮箱</th>
          <th>手机号</th>
          <th>创建时间</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-if="loading">
          <td colspan="7" class="empty">加载中...</td>
        </tr>
        <tr v-else-if="users.length === 0">
          <td colspan="7" class="empty">暂无用户</td>
        </tr>
        <tr v-for="u in users" :key="u.id">
          <td>{{ u.id }}</td>
          <td>{{ u.name }}</td>
          <td>{{ u.age }}</td>
          <td>{{ u.email || '-' }}</td>
          <td>{{ u.phone || '-' }}</td>
          <td>{{ formatTime(u.created_at) }}</td>
          <td class="actions">
            <button class="btn" @click="openEdit(u)">编辑</button>
            <button class="btn danger" @click="remove(u)">删除</button>
          </td>
        </tr>
      </tbody>
    </table>

    <div v-if="dialogVisible" class="modal-mask" @click.self="closeDialog">
      <div class="modal">
        <h3>{{ editing ? '编辑用户' : '新增用户' }}</h3>
        <form @submit.prevent="submit">
          <label>
            姓名
            <input v-model="form.name" type="text" maxlength="50" />
          </label>
          <label>
            年龄
            <input v-model.number="form.age" type="number" min="0" max="150" />
          </label>
          <label>
            邮箱
            <input v-model="form.email" type="text" maxlength="100" />
          </label>
          <label>
            手机号
            <input v-model="form.phone" type="text" maxlength="20" />
          </label>
          <p v-if="formError" class="error">{{ formError }}</p>
          <div class="modal-actions">
            <button type="button" class="btn" @click="closeDialog">取消</button>
            <button type="submit" class="btn primary" :disabled="submitting">
              {{ submitting ? '提交中...' : '保存' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { listUsers, createUser, updateUser, deleteUser } from '../api/user'

const users = ref([])
const loading = ref(false)
const error = ref('')

const dialogVisible = ref(false)
const editing = ref(false)
const editingId = ref(null)
const submitting = ref(false)
const formError = ref('')

const form = reactive({ name: '', age: 0, email: '', phone: '' })

function formatTime(t) {
  if (!t) return '-'
  const d = new Date(t)
  if (isNaN(d.getTime())) return t
  return d.toLocaleString()
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await listUsers()
    users.value = res.data || []
  } catch (e) {
    error.value = e.message || '加载用户列表失败'
  } finally {
    loading.value = false
  }
}

function resetForm() {
  form.name = ''
  form.age = 0
  form.email = ''
  form.phone = ''
  formError.value = ''
}

function openCreate() {
  editing.value = false
  editingId.value = null
  resetForm()
  dialogVisible.value = true
}

function openEdit(u) {
  editing.value = true
  editingId.value = u.id
  form.name = u.name
  form.age = u.age
  form.email = u.email || ''
  form.phone = u.phone || ''
  formError.value = ''
  dialogVisible.value = true
}

function closeDialog() {
  dialogVisible.value = false
}

function validate() {
  if (!form.name || !form.name.trim()) return '姓名不能为空'
  const age = Number(form.age)
  if (isNaN(age) || age < 0 || age > 150) return '年龄范围非法（0-150）'
  return ''
}

async function submit() {
  const msg = validate()
  if (msg) {
    formError.value = msg
    return
  }
  submitting.value = true
  formError.value = ''
  const payload = {
    name: form.name.trim(),
    age: Number(form.age),
    email: form.email.trim(),
    phone: form.phone.trim()
  }
  try {
    if (editing.value) {
      await updateUser(editingId.value, payload)
    } else {
      await createUser(payload)
    }
    dialogVisible.value = false
    await load()
  } catch (e) {
    formError.value = e.message || '提交失败'
  } finally {
    submitting.value = false
  }
}

async function remove(u) {
  if (!window.confirm(`确认删除用户「${u.name}」吗？`)) return
  error.value = ''
  try {
    await deleteUser(u.id)
    await load()
  } catch (e) {
    error.value = e.message || '删除失败'
  }
}

onMounted(load)
</script>

<style scoped>
.user-list {
  padding: 16px;
}
.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.table {
  width: 100%;
  border-collapse: collapse;
}
.table th,
.table td {
  border: 1px solid #e5e7eb;
  padding: 8px 10px;
  text-align: left;
  font-size: 14px;
}
.table th {
  background: #f9fafb;
}
.empty {
  text-align: center;
  color: #9ca3af;
}
.actions {
  display: flex;
  gap: 6px;
}
.btn {
  padding: 4px 10px;
  border: 1px solid #d1d5db;
  background: #fff;
  border-radius: 4px;
  cursor: pointer;
  font-size: 13px;
}
.btn.primary {
  background: #2563eb;
  border-color: #2563eb;
  color: #fff;
}
.btn.danger {
  color: #dc2626;
  border-color: #fca5a5;
}
.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.error {
  color: #dc2626;
  font-size: 13px;
}
.modal-mask {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.35);
  display: flex;
  align-items: center;
  justify-content: center;
}
.modal {
  background: #fff;
  padding: 20px;
  border-radius: 8px;
  width: 360px;
}
.modal label {
  display: block;
  margin-bottom: 10px;
  font-size: 13px;
  color: #374151;
}
.modal input {
  display: block;
  width: 100%;
  margin-top: 4px;
  padding: 6px 8px;
  border: 1px solid #d1d5db;
  border-radius: 4px;
  box-sizing: border-box;
}
.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 12px;
}
</style>
