<template>
	<section
		ref="root"
		class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-md"
	>
		<!-- Employee name stays pinned while this card scrolls past -->
		<div
			class="sticky top-0 z-20 flex items-center justify-between rounded-t-2xl border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-3"
		>
			<h2 class="text-lg font-black uppercase tracking-wider">
				{{ employee.employee_name || employee.name }}
				<span class="ml-2 text-xs font-bold text-[var(--color-text-muted)]">{{
					employee.name
				}}</span>
			</h2>
			<span
				v-if="busy"
				class="flex items-center gap-2 text-xs font-semibold text-[var(--color-text-muted)]"
			>
				<span
					class="h-4 w-4 animate-spin rounded-full border-2 border-[var(--color-employee)] border-t-transparent"
				></span>
				Loading...
			</span>
		</div>

		<div class="p-6">
			<div
				v-if="error"
				class="mb-4 rounded-xl border border-rose-500/20 bg-rose-500/10 px-5 py-3 text-sm font-semibold text-rose-500"
			>
				{{ error }}
			</div>

			<!-- Roughly a loaded card's height, so jumping down the list lands where it should -->
			<div
				v-if="!loaded"
				class="flex min-h-[560px] items-center justify-center text-sm text-[var(--color-text-muted)] italic"
			>
				Loading attendance...
			</div>
			<div
				v-else-if="!days.length"
				class="py-16 text-center text-sm text-[var(--color-text-muted)] italic"
			>
				No attendance for this employee in this range.
			</div>

			<template v-else>
				<!-- Totals -->
				<div class="mb-6 flex flex-wrap gap-3">
					<div
						class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] px-5 py-3 shadow-md"
					>
						<div
							class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							Total hours
						</div>
						<div class="text-2xl font-black">{{ totalHours.toFixed(2) }}</div>
					</div>
					<div
						class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] px-5 py-3 shadow-md"
					>
						<div
							class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							Days marked
						</div>
						<div class="text-2xl font-black">{{ markedDays }}</div>
					</div>
					<div
						class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] px-5 py-3 shadow-md"
						:title="
							`First punch to last punch across the ${hourBalance.presentDays} present day(s), with the ` +
							`tail cut at each day's own shift end and the mid-day exits deducted. ` +
							`${hourBalance.expected.toFixed(2)}h were owed. Today is left out — it is still running.`
						"
					>
						<div
							class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							Shift hours on present days
						</div>
						<div class="text-2xl font-black">
							{{ hourBalance.shiftHours.toFixed(2) }}
						</div>
						<div
							class="text-[10px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							of {{ hourBalance.expected.toFixed(2) }} owed
						</div>
					</div>
					<div
						class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] px-5 py-3 shadow-md"
						:title="
							`Time punched after each day's own shift end, summed over the present days ` +
							`before today`
						"
					>
						<div
							class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							Extra hours
						</div>
						<div class="text-2xl font-black text-emerald-500">
							{{ hourBalance.extra.toFixed(2) }}
						</div>
					</div>
					<div
						class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] px-5 py-3 shadow-md"
						:title="
							`Shift hours left unworked on the ${hourBalance.missingDays} present day(s) that carry more than ` +
							`two punches — the mid-day exits. Overtime is not netted off here. Days with a single in/out ` +
							`pair and today are left out.`
						"
					>
						<div
							class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							Absent hours on present days
						</div>
						<div class="text-2xl font-black text-rose-500">
							{{ hourBalance.missing.toFixed(2) }}
						</div>
					</div>
					<div
						class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] px-5 py-3 shadow-md"
						title="Absent hours less extra hours — what is still owed once the overtime is set against the shortfall"
					>
						<div
							class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							Net (absent − extra)
						</div>
						<div
							class="text-2xl font-black"
							:class="hourBalance.net > 0 ? 'text-rose-500' : 'text-emerald-500'"
						>
							{{ hourBalance.net < 0 ? '−' : ''
							}}{{ Math.abs(hourBalance.net).toFixed(2) }}
						</div>
						<div
							class="text-[10px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							{{
								hourBalance.net > 0
									? 'owed'
									: hourBalance.net < 0
										? 'ahead'
										: 'level'
							}}
						</div>
					</div>
				</div>

				<!-- Summary: days, shifts, breaks and punctuality over the range -->
				<div
					class="mb-6 grid gap-4 rounded-2xl border border-[var(--color-border)] bg-[var(--color-bg)] p-4 lg:grid-cols-2 2xl:grid-cols-4"
				>
					<!-- Days -->
					<div>
						<div
							class="mb-2 text-xs font-black uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							Days
						</div>
						<div class="grid grid-cols-3 gap-2">
							<div
								v-for="cell in dayCells"
								:key="cell.label"
								class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2"
								:title="cell.title"
							>
								<div
									class="text-[10px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
								>
									{{ cell.label }}
								</div>
								<div class="text-xl font-black" :class="cell.tone">
									{{ cell.value }}
									<span v-if="cell.extra" class="text-xs font-bold text-sky-500"
										>({{ cell.extra }})</span
									>
								</div>
							</div>
						</div>
					</div>

					<!-- Shift wise days: each day is matched to the shift closest to its punches -->
					<div>
						<div
							class="mb-2 text-xs font-black uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							Shift wise days
						</div>
						<div v-if="shiftDays.length" class="flex flex-col gap-2">
							<div
								v-for="s in shiftDays"
								:key="s.name"
								class="flex items-center justify-between rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-sm font-bold"
							>
								<span class="flex items-center gap-2">
									<span
										class="h-3 w-3 rounded-full"
										:style="{ background: shiftColor(s.name) }"
									></span>
									{{ s.name }}
								</span>
								<span class="flex items-baseline gap-3">
									<span
										class="text-[10px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
									>
										{{ s.working }} working ·
										<span :class="s.offDays ? 'text-sky-500' : ''"
											>{{ s.offDays }} off day</span
										>
									</span>
									<span class="text-xl font-black">{{ s.count }}</span>
								</span>
							</div>
						</div>
						<div v-else class="text-sm italic text-[var(--color-text-muted)]">
							No days worked yet.
						</div>
					</div>

					<!-- Breaks -->
					<div>
						<div
							class="mb-2 text-xs font-black uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							Breaks
						</div>
						<div class="grid grid-cols-2 gap-2">
							<div
								v-for="cell in breakCells"
								:key="cell.label"
								class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2"
								:title="cell.title"
							>
								<div
									class="text-[10px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
								>
									{{ cell.label }}
								</div>
								<div class="text-xl font-black">{{ cell.value }}</div>
								<div
									v-if="cell.sub"
									class="text-[10px] font-bold text-[var(--color-text-muted)]"
								>
									{{ cell.sub }}
								</div>
							</div>
						</div>
					</div>

					<!-- Punctuality -->
					<div>
						<div
							class="mb-2 text-xs font-black uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							Punctuality
						</div>
						<div class="grid grid-cols-3 gap-2">
							<div
								v-for="cell in punctualityCells"
								:key="cell.label"
								class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2"
								:title="cell.title"
							>
								<div
									class="text-[10px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
								>
									{{ cell.label }}
								</div>
								<div
									class="text-xl font-black"
									:class="cell.value ? cell.tone : ''"
								>
									{{ cell.value }}
								</div>
							</div>
						</div>
					</div>

					<!-- Which days had a break: total and longest break on each -->
					<div
						v-if="summary.breakList.length"
						class="flex flex-wrap items-center gap-2 lg:col-span-2 2xl:col-span-4"
					>
						<span
							class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							Days with break
						</span>
						<span
							v-for="b in summary.breakList"
							:key="b.date"
							class="inline-flex items-center gap-2 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-1 text-sm font-bold"
							:title="`${b.date}: ${b.count} break(s), ${b.total} in all, longest ${b.longest}`"
						>
							{{ b.label }}
							<span class="text-[var(--color-text-muted)]">{{ b.total }}</span>
						</span>
					</div>
				</div>

				<!-- Calendar: one month grid per month in the range, Sunday first -->
				<div v-if="view === 'calendar'" class="flex flex-col gap-6">
					<div v-for="month in calendarMonths" :key="month.key">
						<div
							class="mb-2 text-sm font-black uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							{{ month.label }}
						</div>
						<div class="grid grid-cols-7 gap-2">
							<div
								v-for="wd in WEEKDAYS"
								:key="wd"
								class="text-center text-[10px] font-black uppercase tracking-wider text-[var(--color-text-muted)]"
							>
								{{ wd }}
							</div>
							<template v-for="(cell, ci) in month.cells" :key="ci">
								<div v-if="!cell" class="min-h-[96px]"></div>
								<div
									v-else
									class="flex min-h-[96px] flex-col rounded-xl border px-2 py-1.5"
									:class="calendarCellClass(cell)"
									:title="tooltip(cell)"
								>
									<div class="flex items-center justify-between">
										<span
											class="text-sm font-black"
											:class="
												cell.date === todayIso
													? 'rounded-md bg-[var(--color-employee)] px-1.5 text-white'
													: dayToneText(cell)
											"
										>
											{{ Number(cell.dayLabel) }}
										</span>
										<span
											v-if="cell.calStatus.label"
											class="text-[9px] font-black uppercase tracking-wider"
											:class="cell.calStatus.tone"
										>
											{{ cell.calStatus.label }}
										</span>
									</div>

									<template v-if="cell.calStatus.worked">
										<div class="mt-1 text-lg font-black leading-6">
											{{ cell.hours ? cell.hours.toFixed(2) + 'h' : '—' }}
										</div>
										<div
											v-if="cell.calTimes"
											class="text-[10px] font-bold text-[var(--color-text-muted)]"
										>
											{{ cell.calTimes }}
										</div>
										<div
											class="mt-auto flex flex-wrap items-center gap-1 pt-1"
										>
											<span
												v-if="cell.shiftName"
												class="h-2.5 w-2.5 rounded-full"
												:style="{ background: shiftColor(cell.shiftName) }"
												:title="cell.shiftName"
											></span>
											<span
												v-for="flag in cell.calFlags"
												:key="flag.label"
												class="rounded px-1 text-[9px] font-black uppercase"
												:class="flag.tone"
											>
												{{ flag.label }}
											</span>
										</div>
									</template>
									<div
										v-else-if="cell.holidayNote"
										class="mt-1 line-clamp-2 text-[10px] font-semibold text-[var(--color-text-muted)]"
									>
										{{ cell.holidayNote }}
									</div>
								</div>
							</template>
						</div>
					</div>
				</div>

				<!-- Chart -->
				<div v-else class="overflow-x-auto">
					<div class="flex" :style="{ minWidth: processedDays.length * 52 + 60 + 'px' }">
						<!-- Y axis: working hours. The spacer keeps the ticks level with the
                   plot band, which starts below the row of hour labels. -->
						<div class="w-12 shrink-0">
							<div :style="{ height: LABEL_HEIGHT + 'px' }"></div>
							<div class="relative" :style="{ height: PLOT_HEIGHT + 'px' }">
								<div
									v-for="tick in yTicks"
									:key="tick"
									class="absolute right-2 -translate-y-1/2 text-[10px] font-bold text-[var(--color-text-muted)]"
									:style="{
										bottom:
											((tick - shiftStart) / (yMax - shiftStart)) *
												PLOT_HEIGHT +
											'px',
									}"
								>
									{{ formatHour(tick) }}
								</div>
							</div>
						</div>

						<!-- Plot -->
						<div class="relative flex-1">
							<!-- Gridlines sit behind the bars, in the same band -->
							<div
								class="pointer-events-none absolute inset-x-0"
								:style="{ top: LABEL_HEIGHT + 'px', height: PLOT_HEIGHT + 'px' }"
							>
								<div
									v-for="tick in yTicks"
									:key="tick"
									class="absolute inset-x-0 border-t border-dashed border-[var(--color-border)] opacity-60"
									:style="{
										bottom:
											((tick - shiftStart) / (yMax - shiftStart)) *
												PLOT_HEIGHT +
											'px',
									}"
								></div>
							</div>

							<div class="flex items-end gap-2">
								<div
									v-for="day in processedDays"
									:key="day.date"
									class="flex min-w-[44px] flex-1 flex-col items-center rounded-lg"
									:class="dayToneBg(day)"
									:title="day.holidayNote || undefined"
								>
									<!-- Hours printed on top of every bar -->
									<span
										class="flex items-end text-[10px] font-black"
										:style="{ height: LABEL_HEIGHT + 'px' }"
										:class="dayToneText(day) || 'text-[var(--color-text)]'"
									>
										{{ day.hours ? day.hours.toFixed(2) + 'h' : '—' }}
									</span>
									<div
										class="relative w-full"
										:style="{ height: PLOT_HEIGHT + 'px' }"
									>
										<!-- This day's own shift end: days can be worked on different shifts -->
										<div
											class="pointer-events-none absolute inset-x-0 z-10 border-t-2 border-red-500/60"
											:style="{ bottom: day.shiftEndPx + 'px' }"
											:title="`${day.shiftName || 'Shift'} ends ${formatHour(day.shiftEndH)}`"
										></div>

										<!-- A day nobody worked: hollow across the shift, so the gap is
                           visible without pretending hours were logged -->
										<div
											v-if="day.absent"
											class="absolute w-full rounded-lg border-2 border-dashed border-rose-500/50 hatch-absent"
											:style="{
												bottom: day.absentBottomPx + 'px',
												height: day.absentHeightPx + 'px',
											}"
											:title="tooltip(day)"
										></div>

										<!-- One block per worked stretch; the gaps between them are the
                           breaks the employee punched out for -->
										<div
											v-for="(block, bi) in day.blocks"
											:key="bi"
											class="absolute w-full rounded-lg transition-all"
											:class="block.overtime ? 'hatch-overtime' : ''"
											:style="{
												bottom: block.bottomPx + 'px',
												height: block.heightPx + 'px',
												backgroundColor: shiftColor(day.shiftName),
											}"
											:title="tooltip(day)"
										></div>

										<!-- An unpaired punch has no stretch to sit in, so it is drawn as
                           the single reading it is -->
										<div
											v-for="(tick, ti) in day.ticks"
											:key="'t' + ti"
											class="absolute w-full border-t-2 border-dotted"
											:style="{
												bottom: tick + 'px',
												borderColor: shiftColor(day.shiftName),
											}"
											:title="tooltip(day)"
										></div>
									</div>
									<!-- X axis: the date, with the weekday under it -->
									<span
										class="mt-2 text-[10px] font-bold"
										:class="
											dayToneText(day) || 'text-[var(--color-text-muted)]'
										"
									>
										{{ day.dayLabel }}
									</span>
									<span
										class="text-[9px] font-semibold uppercase"
										:class="
											dayToneText(day) || 'text-[var(--color-text-muted)]'
										"
									>
										{{ day.weekday }}
									</span>
								</div>
							</div>
						</div>
					</div>
				</div>
			</template>
		</div>
	</section>
</template>

<script>
// Shared by every card on the page, so the shift list is fetched once
let cachedShiftTypes = null
let shiftTypesPromise = null
</script>

<script setup>
import { serverCalendarDate } from '../services/serverTime'
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import {
	fetchAttendanceSummary,
	fetchEmployeeCheckinDays,
	fetchEmployeeHolidays,
	fetchShiftTypes,
} from '../api.js'

const props = defineProps({
	employee: { type: Object, required: true },
	fromDate: { type: String, required: true },
	toDate: { type: String, required: true },
	// Bumped by the page on Apply / Reload so every loaded card fetches again
	reloadKey: { type: Number, default: 0 },
	// 'chart' draws the bars, 'calendar' the month grids
	view: { type: String, default: 'chart' },
})
const emit = defineEmits(['day-counts'])

// The band the bars are drawn in, plus the strip above it holding the hour label.
const PLOT_HEIGHT = 300
const LABEL_HEIGHT = 18

// Bars are coloured by the shift the day was worked on. Every Shift Type gets a fixed
// slot from its place in the sorted list, so a shift has the same colour on every card.
const SHIFT_PALETTE = [
	'#10b981', // emerald
	'#3b82f6', // blue
	'#8b5cf6', // violet
	'#f59e0b', // amber
	'#06b6d4', // cyan
	'#ec4899', // pink
	'#84cc16', // lime
	'#6366f1', // indigo
	'#14b8a6', // teal
	'#f97316', // orange
]
const NO_SHIFT_COLOR = '#94a3b8' // slate

// Week off and holiday days from the employee's Holiday List
const holidayList = ref('')
const holidaysByDate = ref({})

function dayToneText(day) {
	if (day.holiday) return 'text-fuchsia-500'
	if (day.weekOff) return 'text-sky-500'
	return ''
}

function dayToneBg(day) {
	if (day.holiday) return 'bg-fuchsia-500/10'
	if (day.weekOff) return 'bg-sky-500/10'
	return ''
}

const shiftTypes = ref(cachedShiftTypes || [])
if (!cachedShiftTypes) {
	shiftTypesPromise ||= fetchShiftTypes()
		.then((rows) => (cachedShiftTypes = rows || []))
		.catch(() => (cachedShiftTypes = []))
	shiftTypesPromise.then((rows) => (shiftTypes.value = rows))
}
const shiftNames = computed(() => shiftTypes.value.map((r) => r.name).sort())

// Used when a day has no shift, or its Shift Type has the marking switched off
const DEFAULT_GRACE_MINUTES = 10

// Late entry / early exit grace of a shift, in hours, from its Shift Type. Only taken
// when the marking is enabled there — HRMS hides the field otherwise, so a stale value
// left behind would be a surprise.
function shiftGrace(name) {
	const row = shiftTypes.value.find((r) => r.name === name)
	const minutes = (enabled, value) =>
		row && enabled ? Number(value) || 0 : DEFAULT_GRACE_MINUTES
	return {
		late: minutes(row?.enable_late_entry_marking, row?.late_entry_grace_period) / 60,
		early: minutes(row?.enable_early_exit_marking, row?.early_exit_grace_period) / 60,
	}
}

function shiftColor(name) {
	if (!name || name === 'No shift') return NO_SHIFT_COLOR
	let i = shiftNames.value.indexOf(name)
	if (i < 0) i = [...name].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 0)
	return SHIFT_PALETTE[i % SHIFT_PALETTE.length]
}

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

const busy = ref(false)
const error = ref('')

const days = ref([])
// { '2026-08-12': [{ hours: 9.5, auto: 0 }, ...] } — the punches behind each bar
const punchesByDate = ref({})
const todayIso = isoDate(serverCalendarDate())

function isoDate(date) {
	const pad = (n) => String(n).padStart(2, '0')
	return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

// Parsed as local time on purpose — new Date('2026-08-09') is UTC midnight and
// can land on the previous day, which would mark the wrong bar as a Sunday.
function parseDate(iso) {
	const [y, m, d] = String(iso).split('-').map(Number)
	return new Date(y, (m || 1) - 1, d || 1)
}
const totalHours = computed(() => days.value.reduce((sum, d) => sum + d.hours, 0))
const markedDays = computed(() => days.value.filter((d) => d.total > 0).length)

// Every day carries the shift it was worked on (matched server-side from its punches).
// A day with no attendance has none, so it falls back to the shift worked most often.
const defaultShift = computed(() => {
	const tally = {}
	for (const d of days.value) {
		if (d.shift && d.shift_start && d.shift_end) {
			const t = (tally[d.shift] ||= { n: 0, start: d.shift_start, end: d.shift_end })
			t.n += 1
		}
	}
	const best = Object.entries(tally).sort((a, b) => b[1].n - a[1].n)[0]
	if (!best) return { name: '', start: 9.5, end: 18.5 } // default 09:30 – 18:30
	return { name: best[0], start: timeToHours(best[1].start), end: timeToHours(best[1].end) }
})

function dayShift(day) {
	if (day.shift_start && day.shift_end) {
		const start = timeToHours(day.shift_start)
		const end = timeToHours(day.shift_end)
		return { name: day.shift, start, end, len: Math.max(0, end - start) }
	}
	const d = defaultShift.value
	return { name: d.name, start: d.start, end: d.end, len: Math.max(0, d.end - d.start) }
}

// Days worked on each shift, most used first
const shiftDays = computed(() => {
	const tally = {}
	for (const d of days.value) {
		const counts = d.counts || {}
		const worked =
			PRESENT_STATUSES.some((status) => counts[status]) ||
			d.hours > 0 ||
			(punchesByDate.value[d.date] || []).length > 0
		if (!worked) continue
		const name = d.shift || 'No shift'
		const t = (tally[name] ||= { name, count: 0, working: 0, offDays: 0 })
		t.count += 1
		// Worked on a week off or holiday of the Holiday List
		if (d.weekOff || d.holiday) t.offDays += 1
		else t.working += 1
	}
	return Object.values(tally).sort((a, b) => b.count - a.count)
})

// A day only owes shift hours if the employee actually turned up. Statuses come from
// the Attendance record; a day carrying hours but no status still counts as worked.
const PRESENT_STATUSES = ['Present', 'Half Day', 'Work From Home']

// Device clocks drift a minute or two either way, so anything under this reads as
// having hit the shift exactly rather than as a surplus or a shortfall.
const HOUR_SLACK = 0.02

// Time actually spent on the clock inside the shift: first punch to last punch,
// with the tail cut at the shift end so overtime stays out, and the mid-day exits
// dropped because only the entry-to-exit pairs are summed.
function inShiftHours(day, sEnd, shift) {
	const punches = punchesByDate.value[day.date] || []

	if (punches.length >= 2) {
		// Even index is an entry, odd its exit — the pairing the sync and the bars use
		let total = 0
		for (let i = 0; i + 1 < punches.length; i += 2) {
			const start = punches[i].hours
			const end = Math.min(punches[i + 1].hours, sEnd)
			if (end > start) total += end - start
		}
		return total
	}

	// A hand-written Attendance has no punches, so its own window is all there is;
	// the break inside it is unknowable and simply not deducted.
	const { inHours, outHours } = getDayTimes(day)
	if (inHours !== null && outHours !== null) {
		return Math.max(0, Math.min(outHours, sEnd) - inHours)
	}
	return Math.min(day.hours || 0, shift)
}

// The mirror of inShiftHours: only the part of each worked stretch that runs past
// the shift end, so a late checkout counts and the breaks before it do not.
function overtimeHours(day, sEnd) {
	const punches = punchesByDate.value[day.date] || []

	if (punches.length >= 2) {
		let total = 0
		for (let i = 0; i + 1 < punches.length; i += 2) {
			const start = Math.max(punches[i].hours, sEnd)
			const end = punches[i + 1].hours
			if (end > start) total += end - start
		}
		return total
	}

	const { outHours } = getDayTimes(day)
	return outHours !== null ? Math.max(0, outHours - sEnd) : 0
}

const hourBalance = computed(() => {
	let presentDays = 0
	let shiftHours = 0
	let expected = 0
	let extra = 0
	let missing = 0
	let missingDays = 0

	for (const day of days.value) {
		// Today is still running — its punches are half in, so it would read as a
		// shortfall every morning. Anything dated later is not owed yet either.
		if (day.date >= todayIso) continue

		const counts = day.counts || {}
		if (!PRESENT_STATUSES.some((status) => counts[status]) && !(day.hours > 0)) continue

		presentDays += 1
		const { end: sEnd, len: shift } = dayShift(day)
		// Half Day owes half the shift, so a half day worked in full is not a shortfall
		const owed = counts['Half Day'] ? shift / 2 : shift
		expected += owed

		// Both figures come off the punches now, split at the shift end: what was worked
		// inside the shift, and what was worked past it. A day can hold both — a late
		// checkout does not cancel a long lunch.
		const worked = inShiftHours(day, sEnd, owed)
		shiftHours += worked
		extra += overtimeHours(day, sEnd)

		// The shortfall is what the shift went unworked, measured against the in-shift
		// figure so overtime cannot paper over it. It only counts once the day has more
		// than the opening in/out pair: two punches mean the employee never stepped out
		// and the gap is just a short shift, not time taken off.
		const short = owed - worked
		if (short > HOUR_SLACK && (punchesByDate.value[day.date] || []).length > 2) {
			missing += short
			missingDays += 1
		}
	}

	// Positive = hours still owed after the overtime is set against them; negative =
	// the employee is ahead. Kept signed so the tile can colour and word itself.
	const net = missing - extra

	return { presentDays, shiftHours, expected, extra, missing, missingDays, net }
})

// The breaks of a day, in hours. Only the odd-indexed gaps are breaks: the day
// opens with an entry, so those are the gaps that follow a completed pair — the
// even ones are the worked stretches themselves.
function dayBreaks(punches) {
	const gaps = []
	for (let i = 1; i + 1 < punches.length; i += 2) {
		const gap = punches[i + 1].hours - punches[i].hours
		if (gap > 0) gaps.push(gap)
	}
	return gaps
}

// Half an hour of grace on a full day: a punch a few minutes late or an early
// leave still worked the day, and device clocks drift on top of that.
const FULL_DAY_BUFFER = 0.5

function shortDate(day) {
	const d = parseDate(day.date)
	return `${String(d.getDate()).padStart(2, '0')} ${d.toLocaleString('en', { month: 'short' })} ${day.weekday}`
}

// Everything the summary panel shows, in one pass over the range. Days after today
// are counted as upcoming only; today counts as present once it has a punch, but is
// left out of early out since the day is still running.
const summary = computed(() => {
	const s = {
		calendarDays: 0,
		workingDays: 0,
		weekOffs: 0,
		holidays: 0,
		upcoming: 0,
		present: 0,
		absent: 0,
		onLeave: 0,
		halfDays: 0,
		fullDays: 0,
		offDaysWorked: 0,
		weekOffWorked: 0,
		breakHours: 0,
		longestBreak: null,
		breakList: [],
		lateIn: 0,
		earlyOut: 0,
		missedPunch: 0,
	}

	for (const day of processedDays.value) {
		s.calendarDays += 1
		if (day.holiday) s.holidays += 1
		else if (day.weekOff) s.weekOffs += 1
		else s.workingDays += 1

		if (day.date > todayIso) {
			s.upcoming += 1
			continue
		}

		const counts = day.counts || {}
		const punches = day.punches || []
		const present =
			PRESENT_STATUSES.some((status) => counts[status]) ||
			day.hours > 0 ||
			punches.length > 0
		if (counts['On Leave']) s.onLeave += 1
		else if (day.absent || (counts['Absent'] && !present)) s.absent += 1
		if (!present) continue

		s.present += 1
		if (day.holiday || day.weekOff) s.offDaysWorked += 1
		if (day.weekOff && !day.holiday) s.weekOffWorked += 1
		if (counts['Half Day']) s.halfDays += 1

		const own = dayShift(day)
		const full = Math.max(0, own.len - FULL_DAY_BUFFER)
		if (full > 0 && day.hours >= full) s.fullDays += 1

		// An odd punch count leaves the last entry without its exit
		if (punches.length % 2 === 1) s.missedPunch += 1

		// Grace comes from the day's own Shift Type
		const grace = shiftGrace(own.name)
		const firstIn = punches.length ? punches[0].hours : day.inHours
		if (firstIn !== null && firstIn > own.start + grace.late) s.lateIn += 1
		const lastOut = punches.length >= 2 ? punches[punches.length - 1].hours : day.outHours
		if (
			day.date < todayIso &&
			punches.length % 2 === 0 &&
			lastOut !== null &&
			lastOut < own.end - grace.early
		)
			s.earlyOut += 1

		const gaps = dayBreaks(punches)
		if (gaps.length) {
			const total = gaps.reduce((a, b) => a + b, 0)
			const longest = Math.max(...gaps)
			s.breakHours += total
			s.breakList.push({
				date: day.date,
				label: shortDate(day),
				count: gaps.length,
				total: formatHour(total),
				longest: formatHour(longest),
			})
			if (!s.longestBreak || longest > s.longestBreak.hours)
				s.longestBreak = { hours: longest, label: shortDate(day) }
		}
	}

	s.breakDays = s.breakList.length
	s.avgBreak = s.breakDays ? s.breakHours / s.breakDays : 0
	return s
})

// The cells of the summary panel, so the template stays one loop per group
const dayCells = computed(() => {
	const s = summary.value
	return [
		{
			label: 'Present days',
			value: s.present,
			extra: `${s.weekOffWorked} on week off`,
			tone: 'text-emerald-500',
			title:
				'Days marked Present / Half Day / Work From Home, or carrying any punch. ' +
				'The bracket counts the ones that fell on a week off.',
		},
		{
			label: 'Absent days',
			value: s.absent,
			tone: 'text-rose-500',
			title: 'Working days up to today with no punch and no leave',
		},
		{ label: 'Half days', value: s.halfDays, tone: 'text-amber-500' },
		{ label: 'On leave', value: s.onLeave, title: 'Days the Attendance record is On Leave' },
		{
			label: 'Full days',
			value: s.fullDays,
			tone: 'text-emerald-500',
			title: 'Days worked at least their own shift length less a 30 minute buffer',
		},
		{
			label: 'Worked on off days',
			value: s.offDaysWorked,
			title: 'Present on a week off or holiday',
		},
		{
			label: 'Upcoming',
			value: s.upcoming,
			title: 'Days in the range after today, not counted anywhere else',
		},
	]
})

const breakCells = computed(() => {
	const s = summary.value
	return [
		{
			label: 'Days with break',
			value: s.breakDays,
			title: 'Days the employee punched out for a break and came back',
		},
		{
			label: 'Total break hours',
			value: formatHour(s.breakHours),
			title: 'Every gap between an exit and the next entry, summed',
		},
		{
			label: 'Average per break day',
			value: formatHour(s.avgBreak),
		},
		{
			label: 'Longest break',
			value: s.longestBreak ? formatHour(s.longestBreak.hours) : '—',
			sub: s.longestBreak?.label,
		},
	]
})

const punctualityCells = computed(() => {
	const s = summary.value
	return [
		{
			label: 'Late in',
			value: s.lateIn,
			tone: 'text-rose-500',
			title: 'First punch after the shift start plus the Late Entry Grace Period of its Shift Type (10 minutes when not set)',
		},
		{
			label: 'Early out',
			value: s.earlyOut,
			tone: 'text-rose-500',
			title: 'Last punch before the shift end less the Early Exit Grace Period of its Shift Type (10 minutes when not set; today left out)',
		},
		{
			label: 'Missed punch',
			value: s.missedPunch,
			tone: 'text-amber-500',
			title: 'Days with an odd number of punches — an entry without its exit',
		},
	]
})

function timeToHours(timeStr) {
	if (!timeStr) return null
	const parts = timeStr.includes(' ') ? timeStr.split(' ')[1].split(':') : timeStr.split(':')
	if (parts.length < 2) return null
	const h = parseInt(parts[0], 10)
	const m = parseInt(parts[1], 10)
	const s = parts[2] ? parseInt(parts[2], 10) : 0
	return h + m / 60 + s / 3600
}

function formatHour(h) {
	const hrs = Math.floor(h)
	const mins = Math.round((h - hrs) * 60)
	return `${String(hrs).padStart(2, '0')}:${String(mins).padStart(2, '0')}`
}

// The axis runs from the earliest shift start to past the latest shift end / exit
const shiftStart = computed(() =>
	Math.min(...days.value.map((d) => dayShift(d).start), defaultShift.value.start),
)

const shiftEnd = computed(() =>
	Math.max(...days.value.map((d) => dayShift(d).end), defaultShift.value.end),
)

const maxOutTime = computed(() => {
	let maxVal = shiftEnd.value
	for (const day of days.value) {
		if (day.out_time) {
			const outHours = timeToHours(day.out_time)
			if (outHours && outHours > maxVal) {
				maxVal = outHours
			}
		}
	}
	return maxVal
})

const yMax = computed(() => Math.ceil(maxOutTime.value + 1))

const yTicks = computed(() => {
	const start = shiftStart.value
	const end = yMax.value
	const ticks = []
	for (let h = start; h <= end; h += 1) {
		ticks.push(h)
	}
	return ticks
})

function getDayTimes(day) {
	let inH = null
	let outH = null
	if (day.in_time) {
		inH = timeToHours(day.in_time)
	}
	if (day.out_time) {
		outH = timeToHours(day.out_time)
	}

	if (day.hours > 0) {
		if (inH === null && outH === null) {
			inH = dayShift(day).start
			outH = dayShift(day).start + day.hours
		} else if (inH === null) {
			inH = Math.max(dayShift(day).start, outH - day.hours)
		} else if (outH === null) {
			outH = inH + day.hours
		}
	}
	return { inHours: inH, outHours: outH }
}

// One drawn block per worked stretch. A stretch that runs past the shift end is cut
// in two so only the overtime part carries the hatch.
function buildBlocks(fromH, toH, sEnd, sStart, range) {
	const blocks = []
	const push = (a, b, overtime) => {
		if (b <= a) return
		blocks.push({
			bottomPx: Math.round((Math.max(0, a - sStart) / range) * PLOT_HEIGHT),
			heightPx: Math.max(3, Math.round(((b - a) / range) * PLOT_HEIGHT)),
			overtime,
		})
	}
	push(fromH, Math.min(toH, sEnd), false)
	push(Math.max(fromH, sEnd), toH, true)
	return blocks
}

const processedDays = computed(() => {
	const sStart = shiftStart.value
	const range = yMax.value - sStart
	if (range <= 0) return []

	return days.value.map((day) => {
		const own = dayShift(day)
		const sEnd = own.end
		const { inHours, outHours } = getDayTimes(day)
		const punches = punchesByDate.value[day.date] || []

		let blocks = []
		// Ticks for punches that no block edge already shows — an odd punch count leaves
		// the last one unpaired, and it would otherwise vanish from the chart entirely.
		let ticks = []

		if (punches.length >= 2) {
			// Even index is an entry, odd its exit — the same pairing the sync uses for
			// working_hours, so the gaps drawn here are the breaks it excluded.
			for (let i = 0; i + 1 < punches.length; i += 2) {
				blocks = blocks.concat(
					buildBlocks(punches[i].hours, punches[i + 1].hours, sEnd, sStart, range),
				)
			}
			if (punches.length % 2 === 1) {
				const last = punches[punches.length - 1]
				ticks.push(Math.round((Math.max(0, last.hours - sStart) / range) * PLOT_HEIGHT))
			}
		} else if (day.hours > 0 && inHours !== null && outHours !== null) {
			// No punches recorded (a hand-written Attendance), so the outer window is all
			// there is to draw.
			blocks = buildBlocks(inHours, outHours, sEnd, sStart, range)
		} else if (punches.length === 1) {
			ticks.push(Math.round((Math.max(0, punches[0].hours - sStart) / range) * PLOT_HEIGHT))
		}

		// A day the employee did not work, drawn hollow across the shift so the gap in
		// the month reads as absence rather than as missing data. Sundays are left blank
		// — nobody is expected in — and so is anything still in the future.
		const absent =
			!blocks.length && !ticks.length && !day.weekOff && !day.holiday && day.date <= todayIso

		return {
			...day,
			inHours,
			outHours,
			punches,
			blocks,
			ticks,
			absent,
			shiftName: own.name,
			shiftEndH: own.end,
			shiftEndPx: Math.round(((own.end - sStart) / range) * PLOT_HEIGHT),
			absentBottomPx: Math.round((Math.max(0, own.start - sStart) / range) * PLOT_HEIGHT),
			absentHeightPx: Math.max(3, Math.round(((own.end - own.start) / range) * PLOT_HEIGHT)),
		}
	})
})

// What a calendar cell shows for its day: the status word, whether it was worked, and
// the late / early / missed punch flags — the same rules the Punctuality panel counts.
function calendarStatus(day) {
	const counts = day.counts || {}
	const punches = day.punches || []
	const worked =
		PRESENT_STATUSES.some((status) => counts[status]) || day.hours > 0 || punches.length > 0
	const off = day.holiday ? 'Holiday' : day.weekOff ? 'Week off' : ''
	const offTone = day.holiday ? 'text-fuchsia-500' : 'text-sky-500'
	if (day.date > todayIso) return { label: off, tone: offTone, worked: false, future: true }
	if (counts['On Leave'] && !worked)
		return { label: 'Leave', tone: 'text-amber-500', worked: false }
	if (!worked) {
		if (off) return { label: off, tone: offTone, worked: false }
		return { label: 'Absent', tone: 'text-rose-500', worked: false, absent: true }
	}
	if (counts['Half Day']) return { label: 'Half day', tone: 'text-amber-500', worked: true }
	if (off) return { label: off, tone: offTone, worked: true }
	return { label: 'Present', tone: 'text-emerald-500', worked: true }
}

function calendarFlags(day) {
	const punches = day.punches || []
	const own = dayShift(day)
	const grace = shiftGrace(own.name)
	const flags = []
	const firstIn = punches.length ? punches[0].hours : day.inHours
	if (firstIn !== null && firstIn > own.start + grace.late)
		flags.push({ label: 'Late', tone: 'bg-rose-500/15 text-rose-500' })
	const lastOut = punches.length >= 2 ? punches[punches.length - 1].hours : day.outHours
	if (
		day.date < todayIso &&
		punches.length % 2 === 0 &&
		lastOut !== null &&
		lastOut < own.end - grace.early
	)
		flags.push({ label: 'Early', tone: 'bg-rose-500/15 text-rose-500' })
	if (punches.length % 2 === 1)
		flags.push({ label: 'Miss', tone: 'bg-amber-500/15 text-amber-500' })
	if (overtimeHours(day, own.end) > HOUR_SLACK)
		flags.push({ label: 'OT', tone: 'bg-emerald-500/15 text-emerald-500' })
	return flags
}

function calendarTimes(day) {
	const punches = day.punches || []
	const first = punches.length ? punches[0].hours : day.inHours
	const last = punches.length >= 2 ? punches[punches.length - 1].hours : day.outHours
	if (first === null) return ''
	const range =
		last !== null && last !== first
			? `${formatHour(first)} – ${formatHour(last)}`
			: formatHour(first)
	return punches.length > 2 ? `${range} · ${punches.length}p` : range
}

function calendarCellClass(cell) {
	const st = cell.calStatus
	if (st.absent) return 'border-dashed border-rose-500/50 hatch-absent'
	if (cell.holiday) return 'border-fuchsia-500/30 bg-fuchsia-500/10'
	if (cell.weekOff) return 'border-sky-500/30 bg-sky-500/10'
	if (st.future) return 'border-[var(--color-border)] opacity-50'
	return 'border-[var(--color-border)] bg-[var(--color-surface)]'
}

// The range split into months, each padded with blanks so its first day lands under
// the right weekday column.
const calendarMonths = computed(() => {
	const months = []
	for (const day of processedDays.value) {
		const key = day.date.slice(0, 7)
		let month = months[months.length - 1]
		if (!month || month.key !== key) {
			const d = parseDate(day.date)
			month = {
				key,
				label: d.toLocaleString('en', { month: 'long', year: 'numeric' }),
				cells: Array(d.getDay()).fill(null),
			}
			months.push(month)
		}
		month.cells.push({
			...day,
			calStatus: calendarStatus(day),
			calFlags: calendarFlags(day),
			calTimes: calendarTimes(day),
		})
	}
	return months
})

function tooltip(day) {
	const parts = Object.entries(day.counts || {}).map(([status, count]) => `${status}: ${count}`)
	const punches = (day.punches || []).map((p) => formatHour(p.hours) + (p.auto ? ' (auto)' : ''))
	const lines = [`${day.date} (${day.weekday})`, `${day.hours.toFixed(2)} hours`, ...parts]
	if (day.holiday) lines.push(`Holiday${day.holidayNote ? ': ' + day.holidayNote : ''}`)
	else if (day.weekOff) lines.push(`Week off${day.holidayNote ? ': ' + day.holidayNote : ''}`)
	if (day.shiftName) lines.push(`Shift: ${day.shiftName} (ends ${formatHour(day.shiftEndH)})`)
	if (punches.length) lines.push(`Punches: ${punches.join(' · ')}`)
	return lines.join('\n')
}

// Every date in the range gets a bar — days with no attendance stay at zero so
// the gaps in the month are visible rather than silently collapsed.
function buildDays(buckets) {
	const byDate = {}
	for (const bucket of buckets) byDate[bucket.key] = bucket

	const start = parseDate(props.fromDate)
	const end = parseDate(props.toDate)
	const out = []
	for (const cursor = new Date(start); cursor <= end; cursor.setDate(cursor.getDate() + 1)) {
		const iso = isoDate(cursor)
		const bucket = byDate[iso]
		out.push({
			date: iso,
			dayLabel: iso.slice(8), // day of the month
			weekday: WEEKDAYS[cursor.getDay()],
			sunday: cursor.getDay() === 0,
			// From the Holiday List; with no list at all, Sunday stays the week off
			weekOff: holidaysByDate.value[iso]
				? !!holidaysByDate.value[iso].weekly_off
				: !holidayList.value && cursor.getDay() === 0,
			holiday: !!(holidaysByDate.value[iso] && !holidaysByDate.value[iso].weekly_off),
			holidayNote: holidaysByDate.value[iso]?.description || '',
			hours: Number(bucket?.hours || 0),
			total: bucket?.total || 0,
			counts: bucket?.counts || {},
			shift: bucket?.shift || null,
			shift_start: bucket?.shift_start || null,
			shift_end: bucket?.shift_end || null,
			in_time: bucket?.in_time || null,
			out_time: bucket?.out_time || null,
		})
	}
	return out
}

const root = ref(null)
const loaded = ref(false)
// Set once the card has come near the screen; cards further down wait until then,
// so opening the page does not fire two requests for every employee at once.
const visible = ref(false)
let observer = null

async function load() {
	busy.value = true
	error.value = ''
	try {
		const [res, punches, holidays] = await Promise.all([
			fetchAttendanceSummary({
				fromDate: props.fromDate || null,
				toDate: props.toDate || null,
				groupBy: 'date',
				employee: props.employee.name,
			}),
			fetchEmployeeCheckinDays({
				employee: props.employee.name,
				fromDate: props.fromDate,
				toDate: props.toDate,
			}),
			fetchEmployeeHolidays({
				employee: props.employee.name,
				fromDate: props.fromDate,
				toDate: props.toDate,
			}).catch(() => null),
		])
		holidayList.value = holidays?.holiday_list || ''
		holidaysByDate.value = Object.fromEntries((holidays?.days || []).map((h) => [h.date, h]))
		const grouped = {}
		;(punches || []).forEach((p) => {
			const hours = timeToHours(p.time)
			if (hours === null) return
			if (!grouped[p.date]) grouped[p.date] = []
			grouped[p.date].push({ hours, auto: p.auto })
		})
		punchesByDate.value = grouped
		days.value = buildDays(res?.buckets || [])
	} catch (err) {
		console.error('Failed to load the attendance summary:', err)
		error.value = err.message || 'Failed to load the attendance summary.'
		days.value = []
		punchesByDate.value = {}
	} finally {
		busy.value = false
		loaded.value = true
	}
}

watch(
	() => [props.fromDate, props.toDate, props.reloadKey],
	() => {
		if (visible.value) load()
		else loaded.value = false
	},
)

onMounted(() => {
	observer = new IntersectionObserver(
		(entries) => {
			if (!entries.some((e) => e.isIntersecting) || visible.value) return
			visible.value = true
			load()
		},
		{ rootMargin: '600px 0px' },
	)
	observer.observe(root.value)
})

onBeforeUnmount(() => observer?.disconnect())

// Calendar / working days, week offs and holidays live in the page's filter bar,
// next to Apply; the card hands them up whenever its summary changes.
// Kept at the end of setup: watching summary reads everything it depends on, so it must
// come after all of it is declared. First emit waits for mount, so the page is not
// changed while it is still rendering.
const dayCounts = computed(() => {
	const s = summary.value
	return {
		calendarDays: s.calendarDays,
		workingDays: s.workingDays,
		weekOffs: s.weekOffs,
		holidays: s.holidays,
	}
})
watch(dayCounts, (counts) => emit('day-counts', counts))
onMounted(() => emit('day-counts', dayCounts.value))
</script>

<style scoped>
.hatch-overtime {
	background-image: repeating-linear-gradient(
		-45deg,
		rgba(0, 0, 0, 0.3) 0px,
		rgba(0, 0, 0, 0.3) 2px,
		transparent 2px,
		transparent 8px
	);
}

/* Hollow on purpose — no fill colour, only the hatch and the dashed outline */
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
