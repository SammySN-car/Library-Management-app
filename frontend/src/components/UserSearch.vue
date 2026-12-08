<script setup>
import { computed, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import BookShelf from './BookShelf.vue'

const books = ref([])
const query = ref('')
const genre = ref('')
const selected = ref(null)
const error = ref('')
const notice = ref('')
const loading = ref(true)
const busy = ref(false)

async function load() {
  try {
    const { data } = await api.get('/books')
    books.value = data.all_books
    if (selected.value) selected.value = books.value.find((b) => b.id === selected.value.id) || null
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
}
onMounted(load)

const genres = computed(() => [...new Set(books.value.map((b) => b.genre))].sort())
const shown = computed(() => {
  const q = query.value.trim().toLowerCase()
  return books.value.filter((b) => (!genre.value || b.genre === genre.value) &&
    (!q || [b.title, b.author, b.isbn].some((v) => String(v).toLowerCase().includes(q))))
})

function pick(book) {
  selected.value = book
  notice.value = ''
  error.value = ''
  // On phones the details card sits under the shelf.
  if (window.matchMedia('(max-width: 860px)').matches) {
    requestAnimationFrame(() => document.getElementById('book-card')?.scrollIntoView({ behavior: 'smooth', block: 'center' }))
  }
}

async function borrow() {
  busy.value = true
  error.value = ''
  try {
    await api.post('/borrow', { book_id: selected.value.id })
    notice.value = `You've borrowed ${selected.value.title}. It's due back in 14 days.`
    await load()
  } catch (err) {
    error.value = err.response?.status === 409 && /already/.test(err.response.data.message)
      ? 'You already have a copy of this book.'
      : errorMessage(err)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <p class="eyebrow">Catalogue</p>
        <h1 class="page-title">The shelves</h1>
        <p class="page-lead">Pull a book from the shelf to see it and borrow it. Faded spines have every copy out.</p>
      </div>
      <div class="filters">
        <label class="sr-only" for="q">Search books</label>
        <input id="q" v-model="query" class="input" type="search" placeholder="Title, author or ISBN" />
        <label class="sr-only" for="g">Genre</label>
        <select id="g" v-model="genre" class="select">
          <option value="">All genres</option>
          <option v-for="g in genres" :key="g" :value="g">{{ g }}</option>
        </select>
      </div>
    </div>

    <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    <p v-if="notice" class="notice notice-ok" role="status">{{ notice }} <router-link to="/dashboard/loans">See my loans</router-link></p>

    <p v-if="loading" class="muted">Loading the catalogue…</p>
    <div v-else-if="!shown.length" class="panel empty"><strong>No books match</strong>Try another title, author or genre.</div>
    <div v-else class="layout">
      <BookShelf :books="shown" :selected-id="selected?.id ?? null" @select="pick" />
      <aside id="book-card" class="panel card" aria-live="polite">
        <template v-if="selected">
          <p class="eyebrow">{{ selected.genre }}</p>
          <h2 class="book-title">{{ selected.title }}</h2>
          <p class="muted">{{ selected.author }}</p>
          <dl class="facts">
            <div><dt>ISBN</dt><dd class="mono">{{ selected.isbn }}</dd></div>
            <div><dt>On the shelf</dt><dd>{{ selected.available_copies }} of {{ selected.total_copies }}</dd></div>
            <div><dt>Loan</dt><dd>14 days, $1 a day after that</dd></div>
          </dl>
          <button class="btn btn-primary btn-block" type="button" :disabled="busy || selected.available_copies === 0" @click="borrow">
            {{ selected.available_copies === 0 ? 'All copies are out' : busy ? 'Borrowing…' : 'Borrow this book' }}
          </button>
        </template>
        <div v-else class="empty"><strong>Pick a spine</strong>Its details open here.</div>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.filters { display: flex; gap: 10px; flex: 0 1 460px; }
.filters .select { max-width: 170px; }
.layout { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 20px; align-items: start; }
.card { position: sticky; top: 16px; }
.book-title { font-family: var(--display); font-weight: 400; font-size: 24px; line-height: 1.15; margin: 0; }
.facts { margin: 16px 0 18px; border-top: 1px solid var(--line); }
.facts div { display: flex; justify-content: space-between; gap: 12px; padding: 8px 0; border-bottom: 1px solid var(--line); font-size: 14px; }
.facts dt { color: var(--muted); }
.facts dd { margin: 0; text-align: right; }
@media (max-width: 860px) {
  .layout { grid-template-columns: 1fr; }
  .card { position: static; }
  .filters { flex-basis: 100%; }
}
</style>
