<script setup>
import AppShell from '@/components/AppShell.vue'

const links = [
  { to: '/dashboard', label: 'Shelves' },
  { to: '/dashboard/loans', label: 'My loans' },
]
</script>

<template>
  <AppShell :links="links"><RouterView /></AppShell>
</template>
