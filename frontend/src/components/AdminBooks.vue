<script setup>
import { computed, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import { money, spine } from '@/session'

const blank = () => ({ id: null, title: '', author: '', isbn: '', genre: '', total_copies: 1, price: 0 })
const books = ref([])
const form = ref(null)
const query = ref('')
const error = ref('')
const formError = ref('')
const notice = ref('')
const busy = ref(false)
const confirmId = ref(null)

async function load() {
  try {
    const { data } = await api.get('/books')
    books.value = data.all_books
  } catch (err) {
    error.value = errorMessage(err)
  }
}
onMounted(load)

function openForm(book) {
  form.value = book ? { ...book } : blank()
  formError.value = ''
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

async function save() {
  busy.value = true
  formError.value = ''
  try {
    const editing = form.value.id
    if (editing) await api.put(`/admin/book/${form.value.id}`, form.value)
    else await api.post('/admin/book', form.value)
    notice.value = editing ? `Saved ${form.value.title}.` : `Added ${form.value.title} to the catalogue.`
    form.value = null
    await load()
  } catch (err) {
    formError.value = errorMessage(err)
  } finally {
    busy.value = false
  }
}

async function remove(book) {
  try {
    await api.delete(`/admin/book/${book.id}`)
    notice.value = `Removed ${book.title}.`
    confirmId.value = null
    await load()
  } catch (err) {
    error.value = err.response?.status === 409 ? `${book.title} has copies out. Check them in before removing it.` : errorMessage(err)
    confirmId.value = null
  }
}

const genres = computed(() => [...new Set(books.value.map((b) => b.genre))].sort())
const shown = computed(() => {
  const q = query.value.trim().toLowerCase()
  return books.value.filter((b) => !q || [b.title, b.author, b.isbn, b.genre].some((v) => String(v).toLowerCase().includes(q)))
})
</script>

<template>
  <div>
    <div class="page-head">
      <div>
        <p class="eyebrow">Collection</p>
        <h1 class="page-title">Catalogue</h1>
        <p class="page-lead">{{ books.length }} titles, {{ books.reduce((n, b) => n + b.total_copies, 0) }} copies.</p>
      </div>
      <button v-if="!form" class="btn btn-primary" type="button" @click="openForm(null)">Add a book</button>
    </div>
    <p v-if="error" class="notice notice-error" role="alert">{{ error }}</p>
    <p v-if="notice" class="notice notice-ok" role="status">{{ notice }}</p>

    <form v-if="form" class="panel book-form" @submit.prevent="save">
      <h2 class="section-title">{{ form.id ? `Edit ${form.title}` : 'Add a book' }}</h2>
      <p v-if="formError" class="notice notice-error" role="alert">{{ formError }}</p>
      <div class="form-grid">
        <label class="field wide"><span class="field-label">Title</span><input v-model.trim="form.title" class="input" required /></label>
        <label class="field"><span class="field-label">Author</span><input v-model.trim="form.author" class="input" required /></label>
        <label class="field"><span class="field-label">ISBN</span><input v-model.trim="form.isbn" class="input mono" required /></label>
        <label class="field">
          <span class="field-label">Genre</span>
          <input v-model.trim="form.genre" class="input" list="genres" required />
          <datalist id="genres"><option v-for="g in genres" :key="g" :value="g" /></datalist>
        </label>
        <label class="field"><span class="field-label">Copies</span><input v-model.number="form.total_copies" class="input" type="number" min="1" required /></label>
        <label class="field"><span class="field-label">Replacement price ($)</span><input v-model.number="form.price" class="input" type="number" min="0" /></label>
      </div>
      <p v-if="form.id" class="field-hint">Copies can't go below the number currently out.</p>
      <div class="actions" style="margin-top: 18px">
        <button class="btn btn-primary" type="submit" :disabled="busy">{{ busy ? 'Saving…' : form.id ? 'Save changes' : 'Add to catalogue' }}</button>
        <button class="btn btn-secondary" type="button" @click="form = null">Cancel</button>
      </div>
    </form>

    <section class="panel">
      <label class="sr-only" for="cq">Search the catalogue</label>
      <input id="cq" v-model="query" class="input search" type="search" placeholder="Title, author, ISBN or genre" />
      <div v-if="!shown.length" class="empty"><strong>{{ books.length ? 'No books match' : 'The catalogue is empty' }}</strong></div>
      <div v-else class="table-wrap">
        <table class="table">
          <thead><tr><th>Title</th><th>Genre</th><th>ISBN</th><th>On shelf</th><th>Price</th><th /></tr></thead>
          <tbody>
            <tr v-for="b in shown" :key="b.id">
              <td class="title-cell">
                <span class="mini-spine" :style="{ background: spine(b).color }" aria-hidden="true" />
                <span><strong>{{ b.title }}</strong><br /><span class="muted">{{ b.author }}</span></span>
              </td>
              <td>{{ b.genre }}</td>
              <td class="mono">{{ b.isbn }}</td>
              <td><span class="tag" :class="b.available_copies ? 'tag-in' : 'tag-out'">{{ b.available_copies }} / {{ b.total_copies }}</span></td>
              <td class="mono">{{ money(b.price) }}</td>
              <td class="act">
                <button class="btn btn-secondary btn-sm" type="button" @click="openForm(b)">Edit</button>
                <template v-if="confirmId === b.id">
                  <button class="btn btn-primary btn-sm danger" type="button" @click="remove(b)">Remove</button>
                  <button class="btn btn-quiet btn-sm" type="button" @click="confirmId = null">Keep</button>
                </template>
                <button v-else class="btn btn-quiet btn-sm" type="button" @click="confirmId = b.id">Remove</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<style scoped>
.book-form { margin-bottom: 16px; }
.search { max-width: 340px; margin-bottom: 12px; }
.title-cell { display: flex; align-items: center; gap: 12px; }
.mini-spine { flex: none; width: 8px; height: 34px; border-radius: 2px; }
.act { white-space: nowrap; text-align: right; }
.danger { background: var(--late); }
</style>
