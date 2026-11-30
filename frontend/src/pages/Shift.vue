<template>
	<div class="flex h-screen overflow-hidden bg-[var(--color-bg)] text-[var(--color-text)]">
		<HrmsSidebar active="shifts" />

		<main class="flex-1 overflow-hidden bg-[var(--color-bg)] flex flex-col">
			<header
				class="border-b border-[var(--color-border)] bg-[var(--color-surface)] px-8 py-4 flex items-center justify-between shrink-0"
			>
				<div>
					<h1
						class="text-2xl font-black uppercase tracking-wider text-[var(--color-text)]"
					>
						Shifts
					</h1>
					<p class="text-xs text-[var(--color-text-muted)] font-medium">
						Shift Types — timings, late entry / early exit grace and the check-in
						window. The Attendance Chart reads its late in / early out counts from
						here.
					</p>
				</div>

				<div class="flex items-center gap-3">
					<span
						class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-4 py-2 text-xs font-bold text-[var(--color-text-muted)] uppercase tracking-wider"
					>
						{{ filtered.length }} / {{ shifts.length }}
					</span>
					<button
						@click="load"
						:disabled="busy"
						class="flex items-center gap-2 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-5 py-3 font-bold hover:bg-[var(--color-midlight)] active:scale-95 transition-all duration-200 disabled:opacity-50"
					>
						<span>🔄</span> Refresh
					</button>
					<button
						@click="openEditor(null)"
						class="flex items-center gap-2 rounded-xl bg-[var(--color-employee)] text-white px-5 py-3 font-bold hover:brightness-110 active:scale-95 transition-all duration-200 shadow-md"
					>
						<span>➕</span> Add Shift Type
					</button>
				</div>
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
				<div class="relative w-full max-w-xs">
					<span
						class="absolute inset-y-0 left-0 pl-3 flex items-center text-[var(--color-text-muted)]"
						>🔍</span
					>
					<input
						v-model="search"
						type="text"
						placeholder="Search shift..."
						class="w-full pl-10 pr-4 py-2.5 rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] text-sm font-semibold text-[var(--color-text)] placeholder-[var(--color-text-muted)] focus:outline-none focus:border-[var(--color-employee)]"
					/>
				</div>
			</div>

			<div class="flex-1 overflow-auto px-8 py-6">
				<div v-if="busy && !shifts.length" class="py-16 flex flex-col items-center gap-3">
					<div
						class="h-10 w-10 animate-spin rounded-full border-4 border-[var(--color-employee)] border-t-transparent"
					></div>
					<p class="text-sm font-semibold text-[var(--color-text-muted)]">
						Loading shifts...
					</p>
				</div>
				<div
					v-else-if="!filtered.length"
					class="py-16 text-center text-sm text-[var(--color-text-muted)] italic"
				>
					{{ shifts.length ? 'No shift matches the search.' : 'No Shift Types yet.' }}
				</div>

				<table
					v-else
					class="w-full overflow-hidden rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] text-sm shadow-md"
				>
					<thead>
						<tr
							class="border-b border-[var(--color-border)] text-left text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]"
						>
							<th class="px-4 py-3">Shift</th>
							<th class="px-4 py-3">Start</th>
							<th class="px-4 py-3">End</th>
							<th class="px-4 py-3">Length</th>
							<th class="px-4 py-3" title="Late Entry Grace Period">Late grace</th>
							<th class="px-4 py-3" title="Early Exit Grace Period">Early grace</th>
							<th
								class="px-4 py-3"
								title="Check-ins counted from this long before the start, and check-outs until this long after the end"
							>
								Punch window
							</th>
							<th class="px-4 py-3">Auto attendance</th>
							<th class="px-4 py-3"></th>
						</tr>
					</thead>
					<tbody>
						<tr
							v-for="s in filtered"
							:key="s.name"
							class="border-b border-[var(--color-border)] last:border-b-0 hover:bg-[var(--color-midlight)] cursor-pointer"
							@click="openEditor(s)"
						>
							<td class="px-4 py-3 font-black uppercase tracking-wider">
								{{ s.name }}
							</td>
							<td class="px-4 py-3 font-bold">{{ hhmm(s.start_time) }}</td>
							<td class="px-4 py-3 font-bold">{{ hhmm(s.end_time) }}</td>
							<td class="px-4 py-3 font-bold">{{ length(s) }}</td>
							<td class="px-4 py-3">
								<GraceBadge
									:enabled="s.enable_late_entry_marking"
									:minutes="s.late_entry_grace_period"
								/>
							</td>
							<td class="px-4 py-3">
								<GraceBadge
									:enabled="s.enable_early_exit_marking"
									:minutes="s.early_exit_grace_period"
								/>
							</td>
							<td class="px-4 py-3 text-xs font-bold text-[var(--color-text-muted)]">
								−{{ s.begin_check_in_before_shift_start_time }}m / +{{
									s.allow_check_out_after_shift_end_time
								}}m
							</td>
							<td class="px-4 py-3">
								<span
									class="rounded-lg px-2 py-1 text-xs font-bold"
									:class="
										s.enable_auto_attendance
											? 'bg-emerald-500/15 text-emerald-500'
											: 'bg-[var(--color-bg)] text-[var(--color-text-muted)]'
									"
								>
									{{ s.enable_auto_attendance ? 'On' : 'Off' }}
								</span>
							</td>
							<td class="px-4 py-3 text-right">
								<button
									@click.stop="openEditor(s)"
									class="rounded-lg border border-[var(--color-border)] px-3 py-1 text-xs font-bold hover:bg-[var(--color-surface-raised)]"
								>
									Edit
								</button>
							</td>
						</tr>
					</tbody>
				</table>
			</div>
		</main>

		<!-- Editor -->
		<div
			v-if="draft"
			class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
			@click.self="closeEditor"
			@keydown.esc="closeEditor"
		>
			<form
				class="w-full max-w-xl rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-2xl"
				@submit.prevent="save"
			>
				<h2 class="mb-4 text-lg font-black uppercase tracking-wider">
					{{ draft.is_new ? 'New Shift Type' : `Edit ${draft.name}` }}
				</h2>

				<div
					v-if="saveError"
					class="mb-4 rounded-xl border border-rose-500/20 bg-rose-500/10 px-4 py-2 text-sm font-semibold text-rose-500"
				>
					{{ saveError }}
				</div>

				<div class="grid grid-cols-2 gap-4">
					<label class="col-span-2 block">
						<span :class="labelClass">Shift name</span>
						<input
							ref="nameInput"
							v-model="draft.name"
							:disabled="!draft.is_new"
							required
							:class="inputClass"
							class="disabled:opacity-60"
						/>
					</label>
					<label class="block">
						<span :class="labelClass">Start time</span>
						<input
							v-model="draft.start_time"
							type="time"
							required
							:class="inputClass"
						/>
					</label>
					<label class="block">
						<span :class="labelClass">End time</span>
						<input v-model="draft.end_time" type="time" required :class="inputClass" />
					</label>

					<!-- Late entry -->
					<div class="rounded-xl border border-[var(--color-border)] p-3">
						<label class="flex items-center gap-2 text-sm font-bold">
							<input v-model="draft.enable_late_entry_marking" type="checkbox" />
							Late entry marking
						</label>
						<label class="mt-2 block">
							<span :class="labelClass">Grace after start (min)</span>
							<input
								v-model.number="draft.late_entry_grace_period"
								type="number"
								min="0"
								:disabled="!draft.enable_late_entry_marking"
								:class="inputClass"
								class="disabled:opacity-50"
							/>
						</label>
					</div>

					<!-- Early exit -->
					<div class="rounded-xl border border-[var(--color-border)] p-3">
						<label class="flex items-center gap-2 text-sm font-bold">
							<input v-model="draft.enable_early_exit_marking" type="checkbox" />
							Early exit marking
						</label>
						<label class="mt-2 block">
							<span :class="labelClass">Grace before end (min)</span>
							<input
								v-model.number="draft.early_exit_grace_period"
								type="number"
								min="0"
								:disabled="!draft.enable_early_exit_marking"
								:class="inputClass"
								class="disabled:opacity-50"
							/>
						</label>
					</div>

					<label class="block">
						<span :class="labelClass">Check-in from (min before start)</span>
						<input
							v-model.number="draft.begin_check_in_before_shift_start_time"
							type="number"
							min="0"
							:class="inputClass"
						/>
					</label>
					<label class="block">
						<span :class="labelClass">Check-out until (min after end)</span>
						<input
							v-model.number="draft.allow_check_out_after_shift_end_time"
							type="number"
							min="0"
							:class="inputClass"
						/>
					</label>

					<label class="col-span-2 flex items-center gap-2 text-sm font-bold">
						<input v-model="draft.enable_auto_attendance" type="checkbox" />
						Auto attendance (HRMS marks Attendance from the check-ins)
					</label>
				</div>

				<p class="mt-4 text-xs text-[var(--color-text-muted)]">
					With a marking switched off, the Attendance Chart falls back to 10 minutes of
					grace for that side.
				</p>

				<div class="mt-6 flex justify-end gap-3">
					<button
						type="button"
						@click="closeEditor"
						class="rounded-xl border border-[var(--color-border)] px-5 py-2 font-bold hover:bg-[var(--color-midlight)]"
					>
						Cancel
					</button>
					<button
						type="submit"
						:disabled="saving"
						class="rounded-xl bg-[var(--color-employee)] px-5 py-2 font-bold text-white hover:brightness-110 disabled:opacity-50"
					>
						{{ saving ? 'Saving...' : 'Save' }}
					</button>
				</div>
			</form>
		</div>
	</div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, h } from 'vue'
import HrmsSidebar from '../components/HrmsSidebar.vue'
import { fetchShiftTypes, saveShiftType } from '../api.js'

const labelClass = 'text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]'
const inputClass =
	'mt-1 block w-full px-3 py-2 rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] font-semibold focus:outline-none focus:border-[var(--color-employee)]'

// Grace cell: the minutes when the marking is on, "Off" otherwise
const GraceBadge = (props) =>
	props.enabled
		? h('span', { class: 'font-bold' }, `${props.minutes} min`)
		: h(
				'span',
				{
					class: 'text-xs font-bold text-[var(--color-text-muted)]',
					title: 'Marking off — the Attendance Chart uses 10 minutes',
				},
				'Off',
			)
GraceBadge.props = ['enabled', 'minutes']

const shifts = ref([])
const busy = ref(false)
const error = ref('')
const search = ref('')

const filtered = computed(() => {
	const q = search.value.trim().toLowerCase()
	return q ? shifts.value.filter((s) => s.name.toLowerCase().includes(q)) : shifts.value
})

function toMinutes(t) {
	if (!t) return null
	const [hh, mm] = String(t).split(':').map(Number)
	return hh * 60 + (mm || 0)
}

// '9:45:00' → '09:45', the form the time input takes
function hhmm(t) {
	const m = toMinutes(t)
	if (m === null) return ''
	return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`
}

// A shift ending before it starts runs past midnight
function length(s) {
	const start = toMinutes(s.start_time)
	const end = toMinutes(s.end_time)
	if (start === null || end === null) return ''
	const mins = (end - start + 1440) % 1440
	return `${Math.floor(mins / 60)}h ${String(mins % 60).padStart(2, '0')}m`
}

async function load() {
	busy.value = true
	error.value = ''
	try {
		shifts.value = (await fetchShiftTypes()) || []
	} catch (err) {
		console.error('Failed to load the shift types:', err)
		error.value = err.message || 'Failed to load the shift types.'
	} finally {
		busy.value = false
	}
}

const draft = ref(null)
const saving = ref(false)
const saveError = ref('')
const nameInput = ref(null)

function openEditor(shift) {
	saveError.value = ''
	draft.value = shift
		? {
				...shift,
				is_new: false,
				start_time: hhmm(shift.start_time),
				end_time: hhmm(shift.end_time),
				enable_auto_attendance: !!shift.enable_auto_attendance,
				enable_late_entry_marking: !!shift.enable_late_entry_marking,
				enable_early_exit_marking: !!shift.enable_early_exit_marking,
			}
		: {
				is_new: true,
				name: '',
				start_time: '09:30',
				end_time: '18:30',
				enable_auto_attendance: false,
				enable_late_entry_marking: true,
				late_entry_grace_period: 10,
				enable_early_exit_marking: true,
				early_exit_grace_period: 10,
				// HRMS defaults
				begin_check_in_before_shift_start_time: 60,
				allow_check_out_after_shift_end_time: 60,
			}
	nextTick(() => nameInput.value?.focus())
}

function closeEditor() {
	if (!saving.value) draft.value = null
}

async function save() {
	const d = draft.value
	saving.value = true
	saveError.value = ''
	try {
		const saved = await saveShiftType({
			name: d.name,
			start_time: `${d.start_time}:00`,
			end_time: `${d.end_time}:00`,
			is_new: d.is_new ? 1 : 0,
			enable_auto_attendance: d.enable_auto_attendance ? 1 : 0,
			enable_late_entry_marking: d.enable_late_entry_marking ? 1 : 0,
			late_entry_grace_period: d.late_entry_grace_period || 0,
			enable_early_exit_marking: d.enable_early_exit_marking ? 1 : 0,
			early_exit_grace_period: d.early_exit_grace_period || 0,
			begin_check_in_before_shift_start_time: d.begin_check_in_before_shift_start_time || 0,
			allow_check_out_after_shift_end_time: d.allow_check_out_after_shift_end_time || 0,
		})
		const i = shifts.value.findIndex((s) => s.name === saved.name)
		if (i >= 0) shifts.value[i] = saved
		else shifts.value = [...shifts.value, saved].sort((a, b) => a.name.localeCompare(b.name))
		draft.value = null
	} catch (err) {
		console.error('Failed to save the shift type:', err)
		saveError.value = err.message || 'Failed to save the shift type.'
	} finally {
		saving.value = false
	}
}

onMounted(load)
</script>
