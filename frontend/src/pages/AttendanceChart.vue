<template>
	<div class="flex h-screen overflow-hidden bg-[var(--color-bg)] text-[var(--color-text)]">
		<HrmsSidebar active="chart" />

		<main class="flex-1 overflow-hidden bg-[var(--color-bg)] flex flex-col">
			<!-- Header and filters sit outside the scrolling list, so they stay frozen -->
			<header
				class="border-b border-[var(--color-border)] bg-[var(--color-surface)] px-8 py-4 flex items-center justify-between shrink-0"
			>
				<div>
					<h1
						class="text-2xl font-black uppercase tracking-wider text-[var(--color-text)]"
					>
						Attendance Chart
					</h1>
					<p class="text-xs text-[var(--color-text-muted)] font-medium">
						Working hours per day for every employee, one below the other. Each block
						is a stretch between two punches, so the gaps are the breaks. Sundays are
						marked in orange.
					</p>
				</div>

				<!-- Legend: same for every card, so it lives once in the header -->
				<div
					class="ml-6 mr-4 flex flex-wrap items-center gap-4 rounded-2xl border border-[var(--color-border)] bg-[var(--color-bg)] px-5 py-3 text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
				>
					<span class="flex items-center gap-2">
						<span
							class="h-3 w-3 rounded-sm bg-sky-500/25 border border-sky-500/60"
						></span>
						<span class="text-sky-500">Week off</span>
					</span>
					<span class="flex items-center gap-2">
						<span
							class="h-3 w-3 rounded-sm bg-fuchsia-500/25 border border-fuchsia-500/60"
						></span>
						<span class="text-fuchsia-500">Holiday</span>
					</span>
					<span class="flex items-center gap-2">
						<span
							class="h-3 w-3 rounded-sm border border-dashed border-rose-500/60 hatch-absent"
						></span>
						Absent
					</span>
					<span class="flex items-center gap-2">
						<span class="h-3 w-3 rounded-sm bg-slate-400 hatch-overtime"></span>
						Overtime
					</span>
					<span class="flex items-center gap-2">
						<span class="h-0 w-3 border-t-2 border-red-500/60"></span>
						Shift end
					</span>
				</div>

				<!-- Chart / calendar switch, shared by every card -->
				<div
					class="mr-4 flex overflow-hidden rounded-xl border border-[var(--color-border)]"
				>
					<button
						v-for="opt in viewOptions"
						:key="opt.value"
						@click="setView(opt.value)"
						class="px-4 py-3 text-sm font-bold"
						:class="
							view === opt.value
								? 'bg-[var(--color-employee)] text-white'
								: 'hover:bg-[var(--color-midlight)]'
						"
					>
						{{ opt.label }}
					</button>
				</div>

				<button
					@click="reload"
					:disabled="!employees.length"
					class="rounded-xl border border-[var(--color-border)] px-5 py-3 text-sm font-bold hover:bg-[var(--color-midlight)] disabled:opacity-50"
				>
					🔄 Reload
				</button>
			</header>

			<div
				class="shrink-0 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-8 py-4"
			>
				<div
					v-if="error"
					class="mb-3 rounded-xl border border-rose-500/20 bg-rose-500/10 px-5 py-3 text-sm font-semibold text-rose-500"
				>
					{{ error }}
				</div>

				<!-- Filters -->
				<div class="flex flex-wrap items-end gap-4">
					<div>
						<label
							class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
							>Employee</label
						>
						<select
							v-model="employee"
							@change="scrollToEmployee(employee)"
							class="mt-1 block min-w-[220px] px-3 py-2 rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] text-[21px] leading-6 font-semibold focus:outline-none focus:border-[var(--color-employee)]"
						>
							<option v-for="emp in employees" :key="emp.name" :value="emp.name">
								{{ emp.employee_name || emp.name }}
							</option>
						</select>
					</div>

					<DateRangeShift v-model:from="fromDate" v-model:to="toDate" class="items-end gap-2" @shift="apply">
						<div>
							<label
								class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
								>From</label
							>
							<input
								v-model="fromDate"
								type="date"
								class="mt-1 block px-3 py-2 rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] text-[21px] leading-6 font-semibold focus:outline-none focus:border-[var(--color-employee)]"
							/>
						</div>
						<div>
							<label
								class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
								>To</label
							>
							<input
								v-model="toDate"
								type="date"
								class="mt-1 block px-3 py-2 rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] text-[21px] leading-6 font-semibold focus:outline-none focus:border-[var(--color-employee)]"
							/>
						</div>
					</DateRangeShift>

					<button
						@click="apply"
						:disabled="!employees.length"
						class="rounded-xl bg-[var(--color-employee)] text-white px-4 py-2 text-[21px] leading-6 font-bold hover:brightness-110 disabled:opacity-50"
					>
						Apply
					</button>

					<!-- Day counts of the employee in the dropdown, from their Holiday List -->
					<div
						v-for="cell in dayCells"
						:key="cell.label"
						class="rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] px-3 py-1"
						:title="cell.title"
					>
						<div
							class="text-[10px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							{{ cell.label }}
						</div>
						<div class="text-xl leading-6 font-black" :class="cell.tone">
							{{ cell.value ?? '—' }}
						</div>
					</div>

					<div class="ml-auto flex gap-2">
						<button
							v-for="preset in presets"
							:key="preset.label"
							@click="applyPreset(preset)"
							class="rounded-xl border border-[var(--color-border)] px-3 py-2 text-[18px] leading-5 font-bold hover:bg-[var(--color-midlight)]"
						>
							{{ preset.label }}
						</button>
					</div>
				</div>
			</div>

			<div
				ref="scroller"
				class="relative flex-1 overflow-y-auto px-8 pb-8"
				@scroll="onScroll"
			>
				<div v-if="loadingEmployees" class="py-16 flex flex-col items-center gap-3">
					<div
						class="h-10 w-10 animate-spin rounded-full border-4 border-[var(--color-employee)] border-t-transparent"
					></div>
					<p class="text-sm font-semibold text-[var(--color-text-muted)]">
						Loading employees...
					</p>
				</div>
				<div
					v-else-if="!employees.length"
					class="py-16 text-center text-sm text-[var(--color-text-muted)] italic"
				>
					No active employees.
				</div>

				<div
					v-for="emp in employees"
					:key="emp.name"
					:ref="(el) => setCardRef(emp.name, el)"
					:data-employee="emp.name"
					class="pt-6"
				>
					<AttendanceChartCard
						:employee="emp"
						:from-date="appliedFrom"
						:to-date="appliedTo"
						:reload-key="reloadKey"
						:view="view"
						@day-counts="(c) => (dayCounts[emp.name] = c)"
					/>
				</div>
			</div>
		</main>
	</div>
</template>

<script setup>
import DateRangeShift from '../components/DateRangeShift.vue'
import { serverCalendarDate } from '../services/serverTime'
import { ref, reactive, computed, onMounted } from 'vue'
import HrmsSidebar from '../components/HrmsSidebar.vue'
import AttendanceChartCard from '../components/AttendanceChartCard.vue'
import { fetchEmployees } from '../api.js'

const error = ref('')
const loadingEmployees = ref(true)

const employees = ref([])
// The employee the dropdown shows: picked to jump there, and kept in step with the
// card at the top of the list while scrolling.
const employee = ref('')
const fromDate = ref(isoDate(startOfMonth()))
const toDate = ref(isoDate(serverCalendarDate()))
// The range the cards draw — only moves on Apply or a preset, not on every keystroke
// in the date inputs.
const appliedFrom = ref(fromDate.value)
const appliedTo = ref(toDate.value)
const reloadKey = ref(0)

// Calendar / working days, week offs, holidays and present days per employee, sent up by each card
const dayCounts = reactive({})
const dayCells = computed(() => {
	const c = dayCounts[employee.value] || {}
	return [
		{ label: 'Calendar days', value: c.calendarDays, title: 'Every date in the range' },
		{
			label: 'Working days',
			value: c.workingDays,
			title: 'Calendar days less the week offs and holidays of the Holiday List',
		},
		{ label: 'Week offs', value: c.weekOffs, tone: 'text-sky-500' },
		{ label: 'Holidays', value: c.holidays, tone: 'text-fuchsia-500' },
		{
			label: 'Present days',
			value: c.present,
			tone: 'text-emerald-500',
			title: 'Days marked Present / Half Day / Work From Home, or carrying any punch',
		},
	]
})

// Bars or month grids; remembered so the page opens the way it was left
const viewOptions = [
	{ value: 'chart', label: '📊 Chart' },
	{ value: 'calendar', label: '📅 Calendar' },
]
const view = ref(
	localStorage.getItem('attendance-chart-view') === 'calendar' ? 'calendar' : 'chart',
)
function setView(value) {
	view.value = value
	localStorage.setItem('attendance-chart-view', value)
}

const scroller = ref(null)
const cardRefs = {}
function setCardRef(name, el) {
	if (el) cardRefs[name] = el
	else delete cardRefs[name]
}

// Each preset returns the [from, to] it selects. Last month is a calendar month,
// not the trailing 30 days — payroll is run on the month, so the two differ.
const presets = [
	{ label: 'This month', range: () => [startOfMonth(), serverCalendarDate()] },
	{ label: 'Last month', range: () => lastMonth() },
	{ label: 'Last 7 days', range: () => [daysBack(7), serverCalendarDate()] },
	{ label: 'Last 30 days', range: () => [daysBack(30), serverCalendarDate()] },
]

function startOfMonth() {
	const d = serverCalendarDate()
	return new Date(d.getFullYear(), d.getMonth(), 1)
}

function lastMonth() {
	const d = serverCalendarDate()
	// Day 0 of this month is the last day of the previous one
	return [
		new Date(d.getFullYear(), d.getMonth() - 1, 1),
		new Date(d.getFullYear(), d.getMonth(), 0),
	]
}

function daysBack(n) {
	const d = serverCalendarDate()
	d.setDate(d.getDate() - (n - 1))
	return d
}

function isoDate(date) {
	const pad = (n) => String(n).padStart(2, '0')
	return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

function applyPreset(preset) {
	const [start, end] = preset.range()
	fromDate.value = isoDate(start)
	toDate.value = isoDate(end)
	apply()
}

function apply() {
	appliedFrom.value = fromDate.value
	appliedTo.value = toDate.value
	reloadKey.value += 1
}

function reload() {
	reloadKey.value += 1
}

// Set while a dropdown jump is scrolling, so the scroll handler does not flip the
// dropdown to the cards the smooth scroll passes on the way.
let jumping = null

function scrollToEmployee(name) {
	const el = cardRefs[name]
	if (!el || !scroller.value) return
	clearTimeout(jumping)
	// The scroller is relative, so offsetTop is measured from its top
	scroller.value.scrollTo({ top: el.offsetTop, behavior: 'smooth' })
	// Cards near the target load as the scroll arrives and change height, which moves
	// it; line it up once more after they settle.
	jumping = setTimeout(() => {
		scroller.value?.scrollTo({ top: el.offsetTop })
		jumping = setTimeout(() => (jumping = null), 150)
	}, 900)
}

function onScroll() {
	if (jumping || !scroller.value) return
	const top = scroller.value.scrollTop + 40
	let current = employees.value[0]?.name || ''
	for (const emp of employees.value) {
		const el = cardRefs[emp.name]
		if (el && el.offsetTop <= top) current = emp.name
		else if (el) break
	}
	employee.value = current
}

async function loadEmployees() {
	try {
		const res = await fetchEmployees('Active')
		employees.value = res || []
		if (!employee.value && employees.value.length) employee.value = employees.value[0].name
	} catch (err) {
		console.error('Failed to load the employees:', err)
		error.value = err.message || 'Failed to load the employees.'
	} finally {
		loadingEmployees.value = false
	}
}

onMounted(loadEmployees)
</script>

<style scoped>
/* Legend swatches, matching the bar patterns in AttendanceChartCard */
.hatch-overtime {
	background-image: repeating-linear-gradient(
		-45deg,
		rgba(0, 0, 0, 0.3) 0px,
		rgba(0, 0, 0, 0.3) 2px,
		transparent 2px,
		transparent 8px
	);
}

.hatch-absent {
	background-image: repeating-linear-gradient(
		-45deg,
		rgba(244, 63, 94, 0.28) 0px,
		rgba(244, 63, 94, 0.28) 2px,
		transparent 2px,
		transparent 8px
	);
}
</style>
