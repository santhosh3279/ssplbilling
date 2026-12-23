// Loads the script of CashflowReport.vue with its imports stubbed. Today is 22 Dec 2026.
const fs = require('node:fs')
const vm = require('node:vm')

const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

exports.load = stubs => {
  const source = fs.readFileSync('src/pages/CashflowReport.vue', 'utf8')
    .split('<script setup>')[1].split('</script>')[0].replace(/^import .*$/gm, '')
  const context = vm.createContext({
    ref: value => ({ value }), computed: getter => ({ get value() { return getter() } }),
    useRouter: () => ({}), onMounted: () => {}, onUnmounted: () => {},
    localStorage: { getItem: () => 'Company' }, performance,
    setInterval: () => 1, clearInterval: () => {}, setTimeout: () => {},
    formatDMY: value => value, serverToday: () => '2026-12-22', toLocalISO: iso,
    serverCalendarDate: () => new Date(2026, 11, 22, 12),
    addDaysISO: (value, days) => { const d = new Date(`${value}T00:00:00`); d.setDate(d.getDate() + days); return iso(d) },
    getFinancialStatements: async () => ({ profit_and_loss: [], balance_sheet: [] }),
    ...stubs,
  })
  vm.runInContext(source, context)
  return { run: code => vm.runInContext(code, context) }
}
