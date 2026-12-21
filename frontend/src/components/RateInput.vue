<template>
  <input
    ref="inputEl"
    type="text"
    inputmode="text"
    autocomplete="off"
    :value="draft ?? modelValue"
    :class="{ '!bg-[var(--color-danger)] !text-white': invalid }"
    title="Math allowed: + - * /"
    @input="onInput"
    @keydown.enter="onEnter"
    @blur="draft = null"
  />
</template>

<script setup>
// Rate field that accepts typed math (100+18, 1200/12). The model always holds the calculated
// number, updated on every keystroke, so totals and save shortcuts never see a half-typed string.
import { computed, nextTick, ref, watch } from 'vue'
import { evalArithmetic, isArithmetic } from '../utils/arithmetic'

const props = defineProps({
  modelValue: { type: [Number, String], default: 0 },
  precision: { type: Number, default: 2 },
  // First Enter after typed math shows the result and stays; the next Enter reaches the parent.
  enterShowsResult: { type: Boolean, default: false },
})
const emit = defineEmits(['update:modelValue'])

const inputEl = ref(null)
const draft = ref(null) // text being typed; null = show the model
let lastEmitted = null

function calculate(text) {
  if (!text.trim()) return 0
  const value = evalArithmetic(text)
  if (value === null || value < 0) return null
  return isArithmetic(text) ? parseFloat(value.toFixed(props.precision)) : value
}

const invalid = computed(() => draft.value !== null && calculate(draft.value) === null)

function onInput(e) {
  draft.value = e.target.value
  const value = calculate(draft.value)
  if (value === null) return
  lastEmitted = value
  emit('update:modelValue', value)
}

// Runs before the parent's keydown handler: a bad expression keeps focus in the field.
function onEnter(e) {
  const showResult = props.enterShowsResult && draft.value !== null && isArithmetic(draft.value)
  if (!invalid.value && !showResult) return
  e.preventDefault()
  e.stopImmediatePropagation()
  if (invalid.value) return
  draft.value = null
  nextTick(() => inputEl.value?.select())
}

// Rate changed from outside (price list, UOM) while typing: show the new rate.
watch(() => props.modelValue, v => { if (v !== lastEmitted) draft.value = null })

defineExpose({
  focus: opts => inputEl.value?.focus(opts),
  select: () => inputEl.value?.select(),
})
</script>
