<script setup>
import AppShell from '@/components/AppShell.vue'

const links = [
  { to: '/admin', label: 'Desk' },
  { to: '/admin/catalogue', label: 'Catalogue' },
  { to: '/admin/members', label: 'Members' },
  { to: '/admin/reports', label: 'Reports' },
]
</script>

<template>
  <AppShell :links="links"><RouterView /></AppShell>
</template>
