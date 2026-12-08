<script setup>
import { computed, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import { money, niceDate } from '@/session'

const loans = ref([])
const books = ref([])
const members = ref([])
const issue = ref({ user_id: '', book_id: '' })
const filter = ref('out')
const query = ref('')
const error = ref('')
const notice = ref('')
const busy = ref(false)
const busyId = ref(null)

async function load() {
  try {
    const [l, b, m] = await Promise.all([api.get('/borrows'), api.get('/books'), api.get('/admin/members')])
    loans.value = l.data.all_records
    books.value = b.data.all_books
    members.value = m.data.all_users
  } catch (err) {
    error.value = errorMessage(err)
  }
}
onMounted(load)

async function issueBook() {
  busy.value = true
  error.value = ''
  try {
    await api.post('/admin/issue', { user_id: Number(issue.value.user_id), book_id: Number(issue.value.book_id) })
    const b = books.value.find((x) => x.id === Number(issue.value.book_id))
    const m = members.value.find((x) => x.id === Number(issue.value.user_id))
    notice.value = `Issued ${b?.title} to ${m?.full_name}, due in 14 days.`
    issue.value = { user_id: '', book_id: '' }
    await load()
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    busy.value = false
  }
}

async function checkIn(loan) {
  busyId.value = loan.id
  try {
    const { data } = await api.put(`/admin/return/${loan.id}`, {})
    notice.value = `Checked in ${loan.book_title}${data.fine_amount ? `; collect ${money(data.fine_amount)} fine` : ''}.`
    await load()
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    busyId.value = null
  }
}

const counts = computed(() => ({
  out: loans.value.filter((l) => l.status === 'issued').length,
  late: loans.value.filter((l) => l.overdue).length,
}))
const shown = computed(() => {
  const q = query.value.trim().toLowerCase()
  return loans.value.filter((l) =>
    (filter.value === 'all' || (filter.value === 'out' ? l.status === 'issued' : filter.value === 'late' ? l.overdue : l.status === 'returned')) &&
    (!q || [l.book_title, l.user_name, String(l.user_id)].some((v) => String(v || '').toLowerCase().includes(q))))
})
const lendable = computed(() => books.value.filter((b) => b.available_copies > 0))
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <p class="eyebrow">Circulation</p>
        <h1 class="page-title">The desk</h1>
        <p class="page-lead">Issue books to members and check them back in.</p>
      </div>
    </div>
    <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    <p v-if="notice" class="notice notice-ok" role="status">{{ notice }}</p>

    <form class="panel issue" @submit.prevent="issueBook">
      <h2 class="section-title">Issue a book</h2>
      <div class="issue-row">
        <label class="field">
          <span class="field-label">Member</span>
          <select v-model="issue.user_id" class="select" required>
            <option value="" disabled>Choose a member</option>
            <option v-for="m in members" :key="m.id" :value="m.id">{{ m.full_name }} · #{{ m.id }}</option>
          </select>
        </label>
        <label class="field">
          <span class="field-label">Book</span>
          <select v-model="issue.book_id" class="select" required>
            <option value="" disabled>Choose a book on the shelf</option>
            <option v-for="b in lendable" :key="b.id" :value="b.id">{{ b.title }} — {{ b.author }} ({{ b.available_copies }} in)</option>
          </select>
        </label>
        <button class="btn btn-primary" type="submit" :disabled="busy || !issue.user_id || !issue.book_id">{{ busy ? 'Issuing…' : 'Issue for 14 days' }}</button>
      </div>
    </form>

    <section class="panel">
      <div class="toolbar">
        <div class="seg" role="group" aria-label="Show">
          <button type="button" :class="{ on: filter === 'out' }" :aria-pressed="filter === 'out'" @click="filter = 'out'">Out ({{ counts.out }})</button>
          <button type="button" :class="{ on: filter === 'late' }" :aria-pressed="filter === 'late'" @click="filter = 'late'">Overdue ({{ counts.late }})</button>
          <button type="button" :class="{ on: filter === 'returned' }" :aria-pressed="filter === 'returned'" @click="filter = 'returned'">Returned</button>
          <button type="button" :class="{ on: filter === 'all' }" :aria-pressed="filter === 'all'" @click="filter = 'all'">All</button>
        </div>
        <label class="sr-only" for="lq">Search loans</label>
        <input id="lq" v-model="query" class="input search" type="search" placeholder="Book or member" />
      </div>
      <div v-if="!shown.length" class="empty"><strong>No loans here</strong></div>
      <div v-else class="table-wrap">
        <table class="table">
          <thead><tr><th>Book</th><th>Member</th><th>Issued</th><th>Due</th><th>Status</th><th /></tr></thead>
          <tbody>
            <tr v-for="l in shown" :key="l.id">
              <td><strong>{{ l.book_title }}</strong><br /><span class="muted">{{ l.book_author }}</span></td>
              <td>{{ l.user_name }} <span class="muted mono">#{{ l.user_id }}</span></td>
              <td class="mono">{{ niceDate(l.issue_date) }}</td>
              <td class="mono">{{ niceDate(l.due_date) }}</td>
              <td>
                <span v-if="l.overdue" class="tag tag-late">Overdue · {{ money(l.fine_so_far) }}</span>
                <span v-else-if="l.status === 'issued'" class="tag tag-out">Out</span>
                <span v-else class="tag tag-in">Returned{{ l.fine_amount ? ` · ${money(l.fine_amount)}` : '' }}</span>
              </td>
              <td class="act">
                <button v-if="l.status === 'issued'" class="btn btn-secondary btn-sm" type="button" :disabled="busyId === l.id" @click="checkIn(l)">
                  {{ busyId === l.id ? 'Checking in…' : 'Check in' }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<style scoped>
.issue { margin-bottom: 16px; }
.issue-row { display: grid; grid-template-columns: 1fr 1.4fr auto; gap: 12px; align-items: end; }
.toolbar { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 12px; margin-bottom: 12px; }
.search { max-width: 280px; }
.seg { display: inline-flex; flex-wrap: wrap; border: 1px solid var(--line-strong); border-radius: 8px; padding: 3px; gap: 2px; }
.seg button { border: 0; background: none; padding: 6px 12px; border-radius: 6px; cursor: pointer; font-weight: 700; font-size: 13px; color: var(--muted); }
.seg button.on { background: var(--lamp); color: #fff; }
.act { text-align: right; white-space: nowrap; }
@media (max-width: 760px) { .issue-row { grid-template-columns: 1fr; } }
</style>
