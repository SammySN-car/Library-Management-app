<script setup>
import { useRouter } from 'vue-router'
import { clearSession, session } from '@/session'

defineProps({ links: { type: Array, required: true } })
const role = session().role
const router = useRouter()
const logout = () => {
  clearSession()
  router.push('/')
}
</script>

<template>
  <div class="shell">
    <header class="top">
      <div class="top-inner">
        <router-link :to="links[0].to" class="brand">
          <span class="mark" aria-hidden="true"><i /><i /><i /></span>
          Library
        </router-link>
        <nav class="tabs" aria-label="Main">
          <router-link v-for="l in links" :key="l.to" :to="l.to" class="tab" exact-active-class="active">{{ l.label }}</router-link>
        </nav>
        <div class="who">
          <span class="role">{{ role === 'admin' ? 'Librarian' : 'Member' }}</span>
          <button type="button" class="btn btn-quiet btn-sm" @click="logout">Log out</button>
        </div>
      </div>
    </header>
    <main class="main"><slot /></main>
  </div>
</template>

<style scoped>
.top { background: var(--lamp); color: #fff; }
.top-inner { max-width: 1180px; margin: 0 auto; padding: 0 clamp(16px, 3vw, 32px); display: flex; align-items: center; gap: 24px; min-height: 62px; }
.brand { display: flex; align-items: center; gap: 10px; color: #fff; text-decoration: none; font-family: var(--display); font-size: 21px; }
.mark { display: flex; align-items: flex-end; gap: 2px; height: 24px; }
.mark i { display: block; width: 6px; background: #fff; border-radius: 1px; }
.mark i:nth-child(1) { height: 18px; } .mark i:nth-child(2) { height: 24px; background: #e2c27a; } .mark i:nth-child(3) { height: 15px; }
.tabs { display: flex; gap: 2px; flex: 1; }
.tab { padding: 19px 12px; color: #cfe3da; text-decoration: none; font-weight: 700; border-bottom: 3px solid transparent; }
.tab:hover { color: #fff; }
.tab.active { color: #fff; border-bottom-color: #e2c27a; }
.who { display: flex; align-items: center; gap: 6px; }
.role { font-family: var(--mono); font-size: 11px; text-transform: uppercase; letter-spacing: .06em; color: #b9d4c8; }
.who .btn-quiet { color: #cfe3da; }
.who .btn-quiet:hover { color: #fff; }
.main { max-width: 1180px; margin: 0 auto; padding: 32px clamp(16px, 3vw, 32px) 64px; min-width: 0; }
@media (max-width: 720px) {
  .top-inner { flex-wrap: wrap; gap: 0 12px; padding-top: 10px; }
  .brand { flex: 1; }
  .tabs { order: 3; flex-basis: 100%; overflow-x: auto; }
  .tab { padding: 10px; white-space: nowrap; }
  .role { display: none; }
}
</style>
