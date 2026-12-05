<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import {
  borrowBook,
  createUser,
  deleteUser,
  formatError,
  listBooks,
  listUserBooks,
  listUsers,
  returnBook,
  updateUser
} from '../api/client'
import type { Book, User } from '../types'

const users = ref<User[]>([])
const loading = ref(false)
const saving = ref(false)
const deletingId = ref<number | null>(null)
const errorCode = ref('')
const errorMessage = ref('')
const notice = ref('')
const editingId = ref<number | null>(null)
const searchName = ref('')

const form = reactive({
  name: '',
  age: '0',
  email: '',
  phone: ''
})

// 借阅相关
const selectedUser = ref<User | null>(null)
const userBooks = ref<Book[]>([])
const booksLoading = ref(false)
const allBooks = ref<Book[]>([])
const borrowBookId = ref('')
const borrowing = ref(false)
const returningId = ref<number | null>(null)

function formatTime(value?: string): string {
  if (!value) return '-'
  return value.replace('T', ' ').slice(0, 19)
}

function setError(error: unknown) {
  const info = formatError(error)
  errorCode.value = info.code
  errorMessage.value = info.message
  notice.value = ''
}

function clearMessages() {
  errorCode.value = ''
  errorMessage.value = ''
  notice.value = ''
}

function resetForm() {
  editingId.value = null
  form.name = ''
  form.age = '0'
  form.email = ''
  form.phone = ''
}

async function load() {
  loading.value = true
  clearMessages()
  try {
    const data = await listUsers(searchName.value.trim() || undefined)
    users.value = Array.isArray(data) ? data : []
  } catch (error) {
    users.value = []
    setError(error)
  } finally {
    loading.value = false
  }
}

function startEdit(user: User) {
  clearMessages()
  editingId.value = user.id
  form.name = user.name
  form.age = String(user.age)
  form.email = user.email || ''
  form.phone = user.phone || ''
}

async function submit() {
  const age = Number(form.age)
  if (!form.name.trim()) {
    errorCode.value = 'VALIDATION_ERROR'
    errorMessage.value = '姓名不能为空'
    return
  }
  if (!Number.isInteger(age) || age < 0 || age > 150) {
    errorCode.value = 'VALIDATION_ERROR'
    errorMessage.value = '年龄需为 0-150 的整数'
    return
  }
  saving.value = true
  clearMessages()
  const creating = editingId.value === null
  const payload = {
    name: form.name.trim(),
    age,
    email: form.email.trim(),
    phone: form.phone.trim()
  }
  try {
    if (creating) await createUser(payload)
    else await updateUser(editingId.value as number, payload)
    resetForm()
    await load()
    notice.value = creating ? '已新增人员' : '已保存人员'
  } catch (error) {
    setError(error)
  } finally {
    saving.value = false
  }
}

async function remove(user: User) {
  if (!window.confirm(`确定删除「${user.name}」吗？`)) return
  deletingId.value = user.id
  clearMessages()
  try {
    await deleteUser(user.id)
    if (editingId.value === user.id) resetForm()
    if (selectedUser.value?.id === user.id) closeBorrowPanel()
    await load()
    notice.value = '已删除'
  } catch (error) {
    setError(error)
  } finally {
    deletingId.value = null
  }
}

async function openBorrowPanel(user: User) {
  clearMessages()
  selectedUser.value = user
  userBooks.value = []
  borrowBookId.value = ''
  await Promise.all([loadUserBooks(user.id), loadAllBooks()])
}

function closeBorrowPanel() {
  selectedUser.value = null
  userBooks.value = []
  allBooks.value = []
  borrowBookId.value = ''
}

async function loadUserBooks(userId: number) {
  booksLoading.value = true
  try {
    const data = await listUserBooks(userId)
    userBooks.value = Array.isArray(data) ? data : []
  } catch (error) {
    userBooks.value = []
    setError(error)
  } finally {
    booksLoading.value = false
  }
}

async function loadAllBooks() {
  try {
    const data = await listBooks()
    allBooks.value = Array.isArray(data) ? data : []
  } catch (error) {
    allBooks.value = []
    setError(error)
  }
}

async function doBorrow() {
  if (!selectedUser.value) return
  const bookId = Number(borrowBookId.value)
  if (!bookId || !Number.isInteger(bookId)) {
    errorCode.value = 'VALIDATION_ERROR'
    errorMessage.value = '请选择要借出的图书'
    return
  }
  borrowing.value = true
  clearMessages()
  try {
    await borrowBook(selectedUser.value.id, bookId)
    borrowBookId.value = ''
    await Promise.all([loadUserBooks(selectedUser.value.id), loadAllBooks()])
    notice.value = '已借出图书'
  } catch (error) {
    setError(error)
  } finally {
    borrowing.value = false
  }
}

async function doReturn(book: Book) {
  if (!selectedUser.value) return
  returningId.value = book.id
  clearMessages()
  try {
    await returnBook(selectedUser.value.id, book.id)
    await Promise.all([loadUserBooks(selectedUser.value.id), loadAllBooks()])
    notice.value = '已归还图书'
  } catch (error) {
    setError(error)
  } finally {
    returningId.value = null
  }
}

onMounted(load)
</script>

<template>
  <section class="card">
    <header class="card-head">
      <h2>人员</h2>
      <button v-if="editingId !== null" class="btn ghost" type="button" @click="resetForm">
        取消编辑
      </button>
    </header>

    <form class="search-bar" @submit.prevent="submit">
      <input v-model="form.name" type="text" placeholder="姓名" maxlength="50" />
      <input v-model="form.age" type="number" min="0" max="150" placeholder="年龄" />
      <input v-model="form.email" type="email" placeholder="邮箱（可空）" maxlength="100" />
      <input v-model="form.phone" type="text" placeholder="手机号（可空）" maxlength="20" />
      <button class="btn primary" type="submit" :disabled="saving">
        {{ saving ? '保存中…' : editingId === null ? '新增' : '保存' }}
      </button>
    </form>

    <form class="search-bar" @submit.prevent="load">
      <input v-model="searchName" type="text" placeholder="按姓名搜索" maxlength="50" />
      <button class="btn" type="submit" :disabled="loading">搜索</button>
      <button class="btn ghost" type="button" @click="searchName = ''; load()">重置</button>
    </form>

    <p v-if="errorMessage" class="alert error">
      <strong>{{ errorCode }}</strong>
      <span>{{ errorMessage }}</span>
    </p>
    <p v-if="notice" class="alert success">{{ notice }}</p>

    <p v-if="loading" class="muted">加载中…</p>
    <p v-else-if="users.length === 0" class="muted">暂无人员，在上方新增。</p>

    <table v-else class="table">
      <thead>
        <tr>
          <th>ID</th>
          <th>姓名</th>
          <th>年龄</th>
          <th>邮箱</th>
          <th>手机号</th>
          <th>更新时间</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="user in users" :key="user.id">
          <td>{{ user.id }}</td>
          <td>{{ user.name }}</td>
          <td>{{ user.age }}</td>
          <td>{{ user.email || '-' }}</td>
          <td>{{ user.phone || '-' }}</td>
          <td>{{ formatTime(user.updated_at || user.created_at) }}</td>
          <td class="actions">
            <button class="btn ghost" type="button" @click="startEdit(user)">编辑</button>
            <button class="btn ghost" type="button" @click="openBorrowPanel(user)">借阅</button>
            <button
              class="btn danger"
              type="button"
              :disabled="deletingId === user.id"
              @click="remove(user)"
            >
              {{ deletingId === user.id ? '删除中…' : '删除' }}
            </button>
          </td>
        </tr>
      </tbody>
    </table>

    <div v-if="selectedUser" class="borrow-panel">
      <header class="card-head">
        <h3>「{{ selectedUser.name }}」所借图书</h3>
        <button class="btn ghost" type="button" @click="closeBorrowPanel">关闭</button>
      </header>

      <form class="search-bar" @submit.prevent="doBorrow">
        <select v-model="borrowBookId">
          <option value="">选择图书</option>
          <option v-for="b in allBooks" :key="b.id" :value="String(b.id)">
            {{ b.title }}（库存 {{ b.stock }}）
          </option>
        </select>
        <button class="btn primary" type="submit" :disabled="borrowing">
          {{ borrowing ? '借出中…' : '借出' }}
        </button>
      </form>

      <p v-if="booksLoading" class="muted">加载中…</p>
      <p v-else-if="userBooks.length === 0" class="muted">该用户暂无借阅图书。</p>
      <table v-else class="table">
        <thead>
          <tr>
            <th>图书ID</th>
            <th>书名</th>
            <th>作者</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="book in userBooks" :key="book.id">
            <td>{{ book.id }}</td>
            <td>{{ book.title }}</td>
            <td>{{ book.author }}</td>
            <td>
              <button
                class="btn danger"
                type="button"
                :disabled="returningId === book.id"
                @click="doReturn(book)"
              >
                {{ returningId === book.id ? '归还中…' : '归还' }}
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
