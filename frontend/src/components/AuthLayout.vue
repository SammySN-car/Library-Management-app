<script setup>
import BookShelf from './BookShelf.vue'

defineProps({ title: { type: String, required: true }, lead: { type: String, default: '' } })
const demo = [
  ['Middlemarch', 'George Eliot', 'Classic'], ['Dune', 'Frank Herbert', 'Sci-fi'], ['Beloved', 'Toni Morrison', 'Fiction'],
  ['Sapiens', 'Yuval Harari', 'History'], ['Emma', 'Jane Austen', 'Classic'], ['Neuromancer', 'William Gibson', 'Sci-fi'],
  ['Gitanjali', 'Rabindranath Tagore', 'Poetry'], ['The Hobbit', 'J. R. R. Tolkien', 'Fantasy'], ['Ulysses', 'James Joyce', 'Classic'],
].map(([title, author, genre], i) => ({ id: i + 1, title, author, genre, isbn: `${title}${i}`, available_copies: 1 }))
</script>

<template>
  <div class="auth">
    <aside class="art" aria-hidden="true">
      <div class="brand">Library</div>
      <div>
        <p class="big">Every book on the shelf,<br />and when it's due back.</p>
        <div class="mini"><BookShelf :books="demo" /></div>
      </div>
    </aside>
    <main class="form-side">
      <div class="card">
        <h1 class="page-title">{{ title }}</h1>
        <p v-if="lead" class="page-lead">{{ lead }}</p>
        <slot />
      </div>
    </main>
  </div>
</template>

<style scoped>
.auth { min-height: 100vh; display: grid; grid-template-columns: 5fr 6fr; }
.art { background: var(--lamp); color: #fff; padding: 32px clamp(24px, 4vw, 56px); display: flex; flex-direction: column; justify-content: space-between; gap: 32px; }
.brand { font-family: var(--display); font-size: 22px; }
.big { font-family: var(--display); font-size: clamp(30px, 3.6vw, 46px); line-height: 1.1; margin: 0 0 28px; }
.mini { pointer-events: none; max-width: 440px; }
.mini :deep(.shelf) { background: repeating-linear-gradient(to bottom, transparent 0 204px, #e2c27a 204px 216px); }
.form-side { display: grid; place-items: center; padding: 40px 16px; }
.card { width: 100%; max-width: 420px; }
.card :deep(form) { margin-top: 24px; }
@media (max-width: 820px) {
  .auth { grid-template-columns: 1fr; }
  .art { padding: 18px 16px; }
  .art > div:last-child { display: none; }
  .form-side { place-items: start center; padding-top: 28px; }
}
</style>
