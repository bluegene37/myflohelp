<!-- Gene - Dec, 22, 2026: Shared icon action button with teleported hover and focus tooltip -->
<template>
  <span
    ref="triggerRef"
    class="inline-flex shrink-0"
    :class="$attrs.class"
    @mouseenter="showTooltip"
    @mouseleave="hideTooltip"
    @focusin="showTooltip"
    @focusout="hideTooltip"
  >
    <RouterLink
      v-if="to && !disabled"
      :to="to"
      :target="target"
      :rel="rel"
      :aria-label="resolvedLabel"
      :aria-describedby="visible ? tooltipId : undefined"
      :class="btnClasses"
      @click="handleClick"
    >
      <slot />
    </RouterLink>
    <a
      v-else-if="href && !disabled"
      :href="href"
      :target="target"
      :rel="rel"
      :download="download"
      :aria-label="resolvedLabel"
      :aria-describedby="visible ? tooltipId : undefined"
      :class="btnClasses"
      @click="handleClick"
    >
      <slot />
    </a>
    <button
      v-else
      :type="type"
      :disabled="disabled"
      :aria-label="resolvedLabel"
      :aria-describedby="visible ? tooltipId : undefined"
      :class="btnClasses"
      @click="handleClick"
    >
      <slot />
    </button>

    <Teleport to="body">
      <div
        v-if="visible"
        ref="tooltipRef"
        :id="tooltipId"
        role="tooltip"
        :style="{ top: `${coords.top}px`, left: `${coords.left}px` }"
        class="pointer-events-none fixed z-[200] whitespace-nowrap rounded-lg bg-[#10221B] px-2.5 py-1 text-[11px] font-semibold tracking-tight text-[#EDF5F0] shadow-lg ring-1 ring-black/15 dark:bg-[#EDF5F0] dark:text-[#10221B] dark:ring-white/20"
      >
        {{ tooltip }}
        <span
          aria-hidden="true"
          class="absolute h-1.5 w-1.5 rotate-45 bg-[#10221B] dark:bg-[#EDF5F0]"
          :class="coords.side === 'top' ? '-bottom-[3px]' : '-top-[3px]'"
          :style="{ left: `${coords.arrowLeft - 3}px` }"
        />
      </div>
    </Teleport>
  </span>
</template>

<script setup>
// Gene - Dec, 22, 2026: Teleported tooltip positioning and variant styling for icon actions
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'

defineOptions({ inheritAttrs: false })

const props = defineProps({
  tooltip: { type: String, required: true },
  ariaLabel: { type: String, default: '' },
  variant: { type: String, default: 'neutral' },
  size: { type: String, default: 'sm' },
  to: { type: [String, Object], default: null },
  href: { type: String, default: null },
  target: { type: String, default: null },
  rel: { type: String, default: null },
  download: { type: [Boolean, String], default: undefined },
  type: { type: String, default: 'button' },
  disabled: { type: Boolean, default: false },
  active: { type: Boolean, default: false },
  placement: { type: String, default: 'top' }
})

const emit = defineEmits(['click'])

const BASE_CLASSES =
  'inline-flex items-center justify-center rounded-lg border transition-all duration-150 focus:outline-none focus:ring-2 focus:ring-[#0A8F5C]/35 disabled:cursor-not-allowed disabled:opacity-40'

const SIZE_CLASSES = {
  xs: 'h-6 w-6',
  sm: 'h-7 w-7',
  md: 'h-8 w-8'
}

const VARIANT_CLASSES = {
  neutral:
    'border-[#DCEAE2] bg-white text-[#4B6359] hover:border-[#A9DFC3] hover:bg-[#ECF7F1] hover:text-[#077349] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7] dark:hover:border-[#2A493D] dark:hover:bg-[#173026] dark:hover:text-[#72CA9B]',
  primary:
    'border-[#C8E9D7] bg-[#F4FBF7] text-[#0A8F5C] hover:border-[#0A8F5C]/60 hover:bg-[#ECF7F1] hover:text-[#077349] dark:border-[#1E3B2F] dark:bg-[#12261F] dark:text-[#52B667] dark:hover:border-[#52B667]/60 dark:hover:bg-[#173026] dark:hover:text-[#72CA9B]',
  info:
    'border-[#DCEAE2] bg-white text-[#0E7490] hover:border-sky-300 hover:bg-sky-50 hover:text-sky-700 dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-sky-400 dark:hover:border-sky-800 dark:hover:bg-sky-950/40 dark:hover:text-sky-300',
  warning:
    'border-[#DCEAE2] bg-white text-amber-600 hover:border-amber-300 hover:bg-amber-50 hover:text-amber-700 dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-amber-400 dark:hover:border-amber-800 dark:hover:bg-amber-950/40 dark:hover:text-amber-300',
  danger:
    'border-rose-200/80 bg-rose-50/50 text-rose-600 hover:border-rose-300 hover:bg-rose-50 hover:text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/20 dark:text-rose-400 dark:hover:border-rose-800 dark:hover:bg-rose-950/50 dark:hover:text-rose-300',
  ghost:
    'border-transparent bg-transparent text-[#4B6359] hover:bg-[#ECF7F1] hover:text-[#077349] dark:text-[#98B3A7] dark:hover:bg-[#1A2D26] dark:hover:text-[#72CA9B]'
}

const resolvedLabel = computed(() => props.ariaLabel || props.tooltip)

const btnClasses = computed(() => {
  const sizeCls = SIZE_CLASSES[props.size] || SIZE_CLASSES.sm
  const variantCls = VARIANT_CLASSES[props.variant] || VARIANT_CLASSES.neutral
  let activeCls = ''
  if (props.active) {
    activeCls =
      props.variant === 'warning'
        ? 'ring-1 ring-amber-400/50 bg-amber-50/80 border-amber-300 dark:bg-amber-950/40 dark:border-amber-800'
        : 'ring-1 ring-[#0A8F5C]/40 bg-[#ECF7F1] border-[#0A8F5C]/50 dark:bg-[#173026]'
  }
  return [BASE_CLASSES, sizeCls, variantCls, activeCls]
})

const triggerRef = ref(null)
const tooltipRef = ref(null)
const visible = ref(false)
const coords = ref({ top: 0, left: 0, side: 'top', arrowLeft: 10 })
const tooltipId = `action-tip-${Math.random().toString(36).slice(2, 9)}`

let listenersBound = false

function bindListeners() {
  if (listenersBound) return
  window.addEventListener('scroll', hideTooltip, true)
  window.addEventListener('resize', hideTooltip)
  listenersBound = true
}

function unbindListeners() {
  if (!listenersBound) return
  window.removeEventListener('scroll', hideTooltip, true)
  window.removeEventListener('resize', hideTooltip)
  listenersBound = false
}

async function positionTooltip() {
  await nextTick()
  const triggerEl = triggerRef.value
  const tipEl = tooltipRef.value
  if (!triggerEl || !tipEl || !visible.value) return

  const rect = triggerEl.getBoundingClientRect()
  const tipRect = tipEl.getBoundingClientRect()
  const tipWidth = tipRect.width
  const tipHeight = tipRect.height

  const useBottom = props.placement === 'bottom' || rect.top < 44
  const side = useBottom ? 'bottom' : 'top'
  const top = useBottom ? rect.bottom + 7 : rect.top - tipHeight - 7

  const rawLeft = rect.left + rect.width / 2 - tipWidth / 2
  const maxLeft = Math.max(8, window.innerWidth - tipWidth - 8)
  const clampedLeft = Math.min(Math.max(rawLeft, 8), maxLeft)
  const arrowLeft = Math.min(Math.max(rect.left + rect.width / 2 - clampedLeft, 10), Math.max(10, tipWidth - 10))

  coords.value = { top, left: clampedLeft, side, arrowLeft }
}

function showTooltip() {
  if (!props.tooltip) return
  visible.value = true
  bindListeners()
  positionTooltip()
}

function hideTooltip() {
  visible.value = false
  unbindListeners()
}

function handleClick(e) {
  hideTooltip()
  if (!props.disabled) {
    emit('click', e)
  }
}

watch(
  () => props.tooltip,
  () => {
    if (visible.value) {
      if (!props.tooltip) {
        hideTooltip()
      } else {
        positionTooltip()
      }
    }
  }
)

onBeforeUnmount(() => {
  unbindListeners()
})
</script>
