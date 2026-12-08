<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import { money, niceDate } from '@/session'
import DueSlip from './DueSlip.vue'

const loans = ref([])
const error = ref('')
const notice = ref('')
const loading = ref(true)
const busyId = ref(null)
const exportState = ref('idle')
const exportUrl = ref('')
let poll = null

async function load() {
  try {
    const { data } = await api.get('/borrows')
    loans.value = data.all_records
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
}
onMounted(load)
onBeforeUnmount(() => poll && clearInterval(poll))

async function giveBack(loan) {
  busyId.value = loan.id
  error.value = ''
  try {
    const { data } = await api.put(`/admin/return/${loan.id}`, {})
    notice.value = data.fine_amount ? `Returned ${loan.book_title}. Late fine: ${money(data.fine_amount)}.` : `Returned ${loan.book_title}. Thank you.`
    await load()
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    busyId.value = null
  }
}

async function check() {
  const name = localStorage.getItem('file_name')
  if (!name) return
  try {
    const res = await api.get(`/user/export_csv/${name}`, { responseType: 'blob' })
    exportUrl.value = URL.createObjectURL(res.data)
    exportState.value = 'ready'
    if (poll) clearInterval(poll)
  } catch {
    /* not ready */
  }
}
async function startExport() {
  exportState.value = 'working'
  try {
    const { data } = await api.get('/user/export_csv')
    localStorage.setItem('file_name', data.file_name)
    await check()
    if (exportState.value !== 'ready') poll = setInterval(check, 2000)
  } catch {
    exportState.value = 'failed'
  }
}
function doneExport() {
  localStorage.removeItem('file_name')
  if (exportUrl.value) URL.revokeObjectURL(exportUrl.value)
  exportState.value = 'idle'
}

const out = computed(() => loans.value.filter((l) => l.status === 'issued'))
const returned = computed(() => loans.value.filter((l) => l.status !== 'issued'))
const fines = computed(() => returned.value.reduce((n, l) => n + (l.fine_amount || 0), 0))
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <p class="eyebrow">Your card</p>
        <h1 class="page-title">My loans</h1>
        <p class="page-lead">Return a book here or at the desk. Late books cost $1 a day.</p>
      </div>
      <div class="actions">
        <button v-if="exportState === 'idle' || exportState === 'failed'" class="btn btn-secondary" type="button" @click="startExport">Export history (CSV)</button>
        <span v-else-if="exportState === 'working'" class="muted">Preparing your CSV…</span>
        <template v-else>
          <a :href="exportUrl" download="library-history.csv" class="btn btn-primary">Download CSV</a>
          <button class="btn btn-quiet" type="button" @click="doneExport">Done</button>
        </template>
      </div>
    </div>

    <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    <p v-if="notice" class="notice notice-ok" role="status">{{ notice }}</p>

    <h2 class="section-title">Out now</h2>
    <p v-if="loading" class="muted">Loading your loans…</p>
    <div v-else-if="!out.length" class="panel empty">
      <strong>Nothing borrowed</strong>
      <router-link to="/dashboard" class="btn btn-primary" style="margin-top: 12px">Browse the shelves</router-link>
    </div>
    <div v-else class="slips">
      <DueSlip v-for="l in out" :key="l.id" :loan="l">
        <button class="btn btn-secondary btn-sm" type="button" :disabled="busyId === l.id" @click="giveBack(l)">
          {{ busyId === l.id ? 'Returning…' : 'Return book' }}
        </button>
      </DueSlip>
    </div>

    <template v-if="returned.length">
      <div class="history-head">
        <h2 class="section-title">Returned</h2>
        <span class="muted">Fines paid: {{ money(fines) }}</span>
      </div>
      <div class="panel table-wrap">
        <table class="table">
          <thead><tr><th>Book</th><th>Issued</th><th>Due</th><th>Returned</th><th>Fine</th></tr></thead>
          <tbody>
            <tr v-for="l in returned" :key="l.id">
              <td><strong>{{ l.book_title }}</strong><br /><span class="muted">{{ l.book_author }}</span></td>
              <td class="mono">{{ niceDate(l.issue_date) }}</td>
              <td class="mono">{{ niceDate(l.due_date) }}</td>
              <td class="mono">{{ niceDate(l.return_date) }}</td>
              <td>
                <span v-if="l.fine_amount" class="tag tag-late">{{ money(l.fine_amount) }}</span>
                <span v-else class="tag tag-in">On time</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </div>
</template>

<style scoped>
.slips { display: grid; gap: 14px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 260px), 1fr)); }
.history-head { display: flex; justify-content: space-between; align-items: baseline; margin-top: 32px; }
</style>
