<script setup>
import { computed, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'

const members = ref([])
const loans = ref([])
const query = ref('')
const error = ref('')

onMounted(async () => {
  try {
    const [m, l] = await Promise.all([api.get('/admin/members'), api.get('/borrows')])
    members.value = m.data.all_users
    loans.value = l.data.all_records
  } catch (err) {
    error.value = errorMessage(err)
  }
})

const outBy = computed(() => {
  const counts = {}
  for (const l of loans.value) if (l.status === 'issued') counts[l.user_id] = (counts[l.user_id] || 0) + 1
  return counts
})
const lateBy = computed(() => {
  const counts = {}
  for (const l of loans.value) if (l.overdue) counts[l.user_id] = (counts[l.user_id] || 0) + 1
  return counts
})
const shown = computed(() => {
  const q = query.value.trim().toLowerCase()
  return members.value.filter((m) => !q || [m.full_name, m.email_id, String(m.id), String(m.pincode)].some((v) => v.toLowerCase().includes(q)))
})
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <p class="eyebrow">Card holders</p>
        <h1 class="page-title">Members</h1>
        <p class="page-lead">{{ members.length }} members with library cards.</p>
      </div>
    </div>
    <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    <section class="panel">
      <label class="sr-only" for="mq">Search members</label>
      <input id="mq" v-model="query" class="input search" type="search" placeholder="Name, email, card number or pincode" />
      <div v-if="!shown.length" class="empty"><strong>{{ members.length ? 'No members match' : 'No members yet' }}</strong></div>
      <div v-else class="table-wrap">
        <table class="table">
          <thead><tr><th>Card</th><th>Name</th><th>Email</th><th>Address</th><th>Loans</th></tr></thead>
          <tbody>
            <tr v-for="m in shown" :key="m.id">
              <td class="mono">#{{ m.id }}</td>
              <td><strong>{{ m.full_name }}</strong></td>
              <td>{{ m.email_id }}</td>
              <td class="muted">{{ m.address }}, <span class="mono">{{ m.pincode }}</span></td>
              <td>
                <span v-if="lateBy[m.id]" class="tag tag-late">{{ lateBy[m.id] }} overdue</span>
                <span v-else-if="outBy[m.id]" class="tag tag-out">{{ outBy[m.id] }} out</span>
                <span v-else class="muted">—</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<style scoped>
.search { max-width: 360px; margin-bottom: 12px; }
</style>
