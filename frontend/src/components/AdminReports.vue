<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { BarController, BarElement, CategoryScale, Chart, LinearScale, Tooltip } from 'chart.js'
import api, { errorMessage } from '@/api/client'
import { money, niceDate, spine } from '@/session'

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip)

const popularRef = ref(null)
const genreRef = ref(null)
const report = ref(null)
const error = ref('')
const charts = []
const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim()

function bar(canvas, labels, values, colors, horizontal) {
  const ink = css('--muted')
  const font = { family: css('--body'), size: 12 }
  return new Chart(canvas, {
    type: 'bar',
    data: { labels, datasets: [{ data: values, backgroundColor: colors, borderRadius: 3, maxBarThickness: 26 }] },
    options: {
      indexAxis: horizontal ? 'y' : 'x', responsive: true, maintainAspectRatio: false,
      animation: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? false : { duration: 300 },
      plugins: { legend: { display: false } },
      scales: {
        [horizontal ? 'x' : 'y']: { beginAtZero: true, ticks: { precision: 0, color: ink, font }, grid: { color: css('--line') } },
        [horizontal ? 'y' : 'x']: { ticks: { color: ink, font }, grid: { display: false } },
      },
    },
  })
}

onMounted(async () => {
  try {
    const { data } = await api.get('/admin/reports')
    report.value = data
    await nextTick()
    if (data.popular_books.length) {
      charts.push(bar(popularRef.value, data.popular_books.map((b) => b.title), data.popular_books.map((b) => b.borrow_count), css('--lamp'), true))
    }
    if (data.genre_data.length) {
      charts.push(bar(genreRef.value, data.genre_data.map((g) => g.genre), data.genre_data.map((g) => g.count),
        data.genre_data.map((g) => spine({ genre: g.genre }).color), false))
    }
  } catch (err) {
    error.value = errorMessage(err)
  }
})
onBeforeUnmount(() => charts.forEach((c) => c.destroy()))
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <p class="eyebrow">Reports</p>
        <h1 class="page-title">How the library is used</h1>
      </div>
    </div>
    <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    <template v-if="report">
      <dl class="tally">
        <div><dt>Overdue now</dt><dd :style="{ color: report.overdue_list.length ? 'var(--late)' : 'inherit' }">{{ report.overdue_list.length }}</dd></div>
        <div><dt>Fines collected</dt><dd>{{ money(report.total_fine) }}</dd></div>
        <div><dt>Genres</dt><dd>{{ report.genre_data.length }}</dd></div>
      </dl>

      <section class="panel">
        <h2 class="section-title">Overdue</h2>
        <div v-if="!report.overdue_list.length" class="empty"><strong>Nothing overdue</strong>Every loan is within its 14 days.</div>
        <div v-else class="table-wrap">
          <table class="table">
            <thead><tr><th>Book</th><th>Member</th><th>Was due</th><th>Late by</th><th>Fine so far</th></tr></thead>
            <tbody>
              <tr v-for="o in report.overdue_list" :key="o.id">
                <td><strong>{{ o.title }}</strong></td>
                <td>{{ o.user_name }} <span class="muted mono">#{{ o.user_id }}</span></td>
                <td class="mono">{{ niceDate(o.due_date) }}</td>
                <td>{{ o.days_late }} {{ o.days_late === 1 ? 'day' : 'days' }}</td>
                <td><span class="tag tag-late">{{ money(o.days_late) }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <div class="charts">
        <section class="panel">
          <h2 class="section-title">Most borrowed</h2>
          <div v-if="!report.popular_books.length" class="empty"><strong>No loans yet</strong></div>
          <div v-else class="chart"><canvas ref="popularRef" role="img" aria-label="Most borrowed books" /></div>
        </section>
        <section class="panel">
          <h2 class="section-title">Titles by genre</h2>
          <div v-if="!report.genre_data.length" class="empty"><strong>No books yet</strong></div>
          <div v-else class="chart"><canvas ref="genreRef" role="img" aria-label="Number of titles per genre" /></div>
        </section>
      </div>
    </template>
  </div>
</template>

<style scoped>
.charts { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 380px), 1fr)); margin-top: 16px; }
.charts .panel + .panel { margin-top: 0; }
.chart { position: relative; height: 280px; }
</style>
