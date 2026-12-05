<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { checkHealth, formatError } from './api/client'

const healthState = ref<'unknown' | 'ok' | 'down'>('unknown')
const healthDetail = ref('检测中…')
const checking = ref(false)

async function ping() {
  checking.value = true
  try {
    const data = await checkHealth()
    healthState.value = data.status === 'ok' ? 'ok' : 'down'
    healthDetail.value = data.status === 'ok' ? '后端服务正常' : `状态：${data.status}`
  } catch (error) {
    const info = formatError(error)
    healthState.value = 'down'
    healthDetail.value = `${info.code}：${info.message}`
  } finally {
    checking.value = false
  }
}

onMounted(ping)
</script>

<template>
  <div class="app-shell">
    <aside class="sider">
      <div class="brand">
        <h1>业务系统</h1>
        <span class="brand-sub">同一套前端，按菜单维护</span>
      </div>
      <nav class="nav" aria-label="业务菜单">
        <RouterLink to="/books">图书</RouterLink>
        <RouterLink to="/users">人员</RouterLink>
      </nav>
    </aside>

    <div class="app-body">
      <header class="app-header">
        <div class="health" :class="healthState">
          <span class="dot" />
          <span class="health-text">{{ healthDetail }}</span>
          <button class="btn tiny" type="button" :disabled="checking" @click="ping">
            {{ checking ? '检测中' : '重新检测' }}
          </button>
        </div>
      </header>
      <main class="app-main">
        <RouterView />
      </main>
    </div>
  </div>
</template>
