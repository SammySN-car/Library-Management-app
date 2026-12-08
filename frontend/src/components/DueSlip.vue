<script setup>
import { computed } from 'vue'
import { daysUntil, niceDate, spine } from '@/session'

// A loan as the date-due slip from the back of a library book.
const props = defineProps({ loan: { type: Object, required: true } })
const left = computed(() => daysUntil(props.loan.due_date))
const late = computed(() => props.loan.status === 'issued' && left.value < 0)
const colour = computed(() => spine({ genre: props.loan.genre || props.loan.book_title, isbn: props.loan.book_id }).color)
</script>

<template>
  <article class="slip" :style="{ '--c': colour }">
    <header>
      <p class="eyebrow">Date due slip</p>
      <h3 class="title">{{ loan.book_title }}</h3>
      <p class="muted author">{{ loan.book_author }}</p>
    </header>
    <dl class="lines">
      <div><dt>Issued</dt><dd class="mono">{{ niceDate(loan.issue_date) }}</dd></div>
      <div><dt>Due</dt><dd><span class="stamp" :class="{ late }">{{ niceDate(loan.due_date) }}</span></dd></div>
    </dl>
    <p class="when" :class="{ late }">
      <template v-if="late">{{ -left }} {{ -left === 1 ? 'day' : 'days' }} late · fine so far ${{ loan.fine_so_far }}</template>
      <template v-else-if="left === 0">Due today</template>
      <template v-else>{{ left }} {{ left === 1 ? 'day' : 'days' }} left</template>
    </p>
    <div class="foot"><slot /></div>
  </article>
</template>

<style scoped>
.slip {
  background: #fff; border: 1px solid var(--line); border-radius: 6px; padding: 18px 18px 14px;
  border-top: 6px solid var(--c);
  background-image: repeating-linear-gradient(transparent 0 31px, var(--surface-2) 31px 32px);
}
.title { font-family: var(--display); font-weight: 400; font-size: 19px; margin: 0; line-height: 1.2; }
.author { margin: 2px 0 12px; }
.lines { margin: 0; }
.lines div { display: flex; justify-content: space-between; align-items: center; padding: 4px 0; }
.lines dt { color: var(--muted); font-size: 13px; }
.lines dd { margin: 0; }
.stamp {
  display: inline-block; font-family: var(--mono); font-weight: 500; font-size: 13px; text-transform: uppercase;
  color: var(--lamp); border: 2px solid currentColor; border-radius: 4px; padding: 1px 8px; transform: rotate(-3deg);
}
.stamp.late { color: var(--late); }
.when { font-weight: 700; margin: 10px 0 0; color: var(--brass); }
.when.late { color: var(--late); }
.foot { margin-top: 12px; display: flex; gap: 8px; }
.foot:empty { display: none; }
</style>
