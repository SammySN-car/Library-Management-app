<script setup>
import { spine } from '@/session'

// The catalogue as a shelf: each book is a spine, coloured by genre and sized by its ISBN.
defineProps({ books: { type: Array, required: true }, selectedId: { type: Number, default: null } })
defineEmits(['select'])
</script>

<template>
  <div class="shelf" role="list" aria-label="Books">
    <div v-for="book in books" :key="book.id" class="slot" role="listitem">
    <button
      type="button"
      class="spine"
      :class="{ on: book.id === selectedId, out: book.available_copies === 0 }"
      :style="{ '--c': spine(book).color, height: `${spine(book).height}px`, width: `${spine(book).width}px` }"
      :aria-pressed="book.id === selectedId"
      :aria-label="`${book.title} by ${book.author}${book.available_copies === 0 ? ', all copies out' : ''}`"
      :title="`${book.title} — ${book.author}`"
      @click="$emit('select', book)"
    >
      <span class="band" aria-hidden="true" />
      <span class="spine-title">{{ book.title }}</span>
      <span class="spine-author" aria-hidden="true">{{ book.author.split(' ').slice(-1)[0] }}</span>
    </button>
    </div>
  </div>
</template>

<style scoped>
.shelf {
  /* every row is one 216px slot tall, so each row of spines stands on its own plank */
  display: flex; flex-wrap: wrap; gap: 0 4px; padding: 0 16px;
  background: repeating-linear-gradient(to bottom, transparent 0 204px, var(--shelf) 204px 216px);
  border-radius: 6px;
}
.slot { height: 216px; display: flex; align-items: flex-end; padding-bottom: 12px; }
.spine {
  position: relative; flex: none; padding: 26px 0 10px;
  background: var(--c); color: #fff; border: 0; border-radius: 3px 3px 1px 1px; cursor: pointer;
  display: flex; flex-direction: column; align-items: center; justify-content: space-between;
  box-shadow: inset -4px 0 0 rgba(0, 0, 0, .18), inset 3px 0 0 rgba(255, 255, 255, .12);
  transition: transform .15s ease;
}
.spine:hover { transform: translateY(-6px); }
.spine.on { transform: translateY(-12px); outline: 3px solid var(--brass); outline-offset: 1px; }
.spine.out { opacity: .45; }
.band { position: absolute; top: 10px; left: 0; right: 0; height: 6px; background: rgba(255, 255, 255, .28); }
.spine-title {
  writing-mode: vertical-rl; transform: rotate(180deg);
  font-family: var(--display); font-size: 13px; line-height: 1.1;
  max-height: calc(100% - 40px); overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.spine-author { font-family: var(--mono); font-size: 8px; text-transform: uppercase; opacity: .8; max-width: 90%; overflow: hidden; }
@media (prefers-reduced-motion: reduce) { .spine:hover, .spine.on { transform: none; } }
</style>
