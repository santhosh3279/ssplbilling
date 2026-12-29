<template>
  <div class="flex h-screen flex-col bg-[var(--color-bg)] overflow-hidden text-[var(--color-text)]">
    <header class="shrink-0 flex items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-3">
      <div class="flex items-center gap-4">
        <button
          class="rounded-lg px-3 py-1.5 text-sm font-semibold text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] transition-colors"
          @click="router.push('/')"
        >
          &larr; Dashboard
        </button>
        <div>
          <h1 class="text-lg font-bold uppercase tracking-wider">WhatsApp Chat</h1>
          <p class="text-[10px] text-[var(--color-text-muted)] uppercase tracking-widest font-medium">Business number via OpenWA</p>
        </div>
      </div>
      <button
        class="rounded-lg px-3 py-1.5 text-sm font-semibold text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)]"
        :disabled="loadingChats"
        @click="loadChats"
      >
        {{ loadingChats ? 'Loading…' : '↻ Refresh' }}
      </button>
    </header>

    <p v-if="error" class="shrink-0 bg-[var(--color-danger)]/15 px-4 py-2 text-sm text-[var(--color-danger)]">{{ error }}</p>

    <div class="flex flex-1 min-h-0">
      <!-- Chat list -->
      <aside
        class="w-full text-[19.2px] md:w-80 lg:w-96 shrink-0 flex-col border-r border-[var(--color-border)] bg-[var(--color-surface)]"
        :class="active ? 'hidden md:flex' : 'flex'"
      >
        <div class="space-y-2 border-b border-[var(--color-border)] p-3">
          <input
            ref="searchEl"
            v-model="search"
            type="text"
            placeholder="Search chats and contacts (F3)"
            @keydown.down.prevent="moveHit('chat', 1)"
            @keydown.up.prevent="moveHit('chat', -1)"
            @keydown.enter.prevent="pickHit('chat')"
            class="w-full rounded-lg bg-[var(--color-bg)] px-3 py-2 text-[1.3125rem] focus:bg-[var(--color-info)]/15 focus:outline-none"
          />
          <form class="flex gap-2" @submit.prevent="startChat">
            <input
              v-model="newNumber"
              type="tel"
              placeholder="New chat: mobile number"
              class="min-w-0 flex-1 rounded-lg bg-[var(--color-bg)] px-3 py-2 text-[1.3125rem] focus:bg-[var(--color-info)]/15 focus:outline-none"
            />
            <button
              type="submit"
              :disabled="!newNumber || starting"
              class="rounded-lg bg-[#25D366] px-3 py-2 text-[14.4px] font-bold text-black disabled:opacity-50"
            >
              {{ starting ? '…' : 'Start' }}
            </button>
          </form>
        </div>

        <div ref="chatListEl" class="flex-1 overflow-y-auto">
          <div v-if="loadingChats && !chats.length" class="p-6 text-center text-[14.4px] text-[var(--color-text-muted)] animate-pulse">Loading chats…</div>
          <div v-else-if="!filteredChats.length" class="p-6 text-center text-[14.4px] text-[var(--color-text-muted)]">
            {{ searchingAll ? `Searching ${searchingAll}…` : searchAllError ? 'Not in the loaded chats' : 'No chats' }}
          </div>
          <button
            v-for="(c, i) in filteredChats"
            :key="c.id"
            :data-hit="i"
            class="flex w-full items-center gap-3 px-3 py-3 text-left transition-colors"
            :class="active?.id === c.id ? 'bg-[var(--color-success)]/20' : chatHit === i ? 'bg-[var(--color-info)]/15' : 'hover:bg-[var(--color-surface-raised)]'"
            @click="openChat(c)"
          >
            <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[var(--color-surface-raised)] text-[14.4px] font-bold">
              {{ c.is_group ? '👥' : initials(c.name) }}
            </div>
            <div class="min-w-0 flex-1">
              <div class="flex items-baseline justify-between gap-2">
                <span class="truncate font-semibold">{{ c.name }}</span>
                <span
                  v-if="c.archived || c.is_new"
                  class="shrink-0 rounded bg-[var(--color-surface-raised)] px-1.5 text-[12px] font-semibold uppercase text-[var(--color-text-muted)]"
                >{{ c.is_new ? 'New chat' : 'Archived' }}</span>
                <span class="flex-1"></span>
                <span class="shrink-0 text-[18px] text-[var(--color-text-muted)]">{{ shortTime(c.timestamp) }}</span>
              </div>
              <div class="flex items-center justify-between gap-2">
                <span class="truncate text-[13.2px] text-[var(--color-text-muted)]">{{ preview(c) }}</span>
                <span class="flex-1"></span>
                <span v-if="c.timestamp && !isToday(c.timestamp)" class="shrink-0 text-[18px] text-[var(--color-text-muted)]">{{ clock(c.timestamp) }}</span>
                <span
                  v-if="c.unread"
                  class="shrink-0 rounded-full bg-[#25D366] px-1.5 text-[12px] font-bold text-black"
                >{{ c.unread }}</span>
              </div>
            </div>
          </button>
          <div v-if="searchingAll && filteredChats.length" class="p-3 text-center text-[13.2px] text-[var(--color-text-muted)] animate-pulse">Searching {{ searchingAll }}…</div>
          <div v-else-if="searchAllError" class="p-3 text-center text-[13.2px] text-[var(--color-danger)]">
            {{ searchAllError }}
          </div>
        </div>
      </aside>

      <!-- Thread -->
      <section class="min-w-0 flex-1 flex-col" :class="active ? 'flex' : 'hidden md:flex'">
        <div v-if="!active" class="flex flex-1 items-center justify-center text-sm text-[var(--color-text-muted)]">
          Pick a chat on the left, or start one with a mobile number.
        </div>

        <template v-else>
          <div class="shrink-0 flex items-center gap-3 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2">
            <button class="md:hidden rounded px-2 py-1 text-lg" @click="closeChat">&larr;</button>
            <div class="flex min-w-0 items-baseline gap-3">
              <span class="truncate font-bold">{{ active.name }}</span>
              <span class="shrink-0 font-mono text-[var(--color-text-muted)]">{{ chatSubtitle }}</span>
            </div>
          </div>

          <div ref="threadEl" class="flex-1 overflow-y-auto px-4 py-3 space-y-1" @scroll="onThreadScroll">
            <div v-if="loadingThread && !messages.length" class="py-6 text-center text-sm text-[var(--color-text-muted)] animate-pulse">Loading messages…</div>
            <template v-for="(m, i) in messages" :key="m.id || i">
              <div v-if="dayLabel(m, messages[i - 1])" class="py-2 text-center">
                <span class="rounded-full bg-[var(--color-surface-raised)] px-3 py-0.5 text-[10px] uppercase tracking-wider text-[var(--color-text-muted)]">
                  {{ dayLabel(m, messages[i - 1]) }}
                </span>
              </div>
              <div class="group flex items-center gap-1" :class="m.from_me && 'flex-row-reverse'">
                <div
                  class="max-w-[80%] rounded-xl text-[1.09375rem] leading-snug"
                  :class="[
                    m.type === 'sticker' ? '' : m.from_me ? 'bg-[#25D366]/25 shadow-sm' : 'bg-[var(--color-surface)] shadow-sm',
                    INLINE_TYPES.has(m.type) ? 'p-1' : 'px-3 py-1.5',
                  ]"
                >
                  <div
                    v-if="active.is_group && !m.from_me && m.author"
                    class="text-[11px] font-semibold text-[var(--color-info)]"
                    :class="INLINE_TYPES.has(m.type) && 'px-2 pt-0.5'"
                  >
                    {{ m.author.split('@')[0] }}
                  </div>
                  <div
                    v-if="m.quoted"
                    class="mb-1 line-clamp-3 whitespace-pre-wrap break-words rounded-lg bg-[var(--color-text)]/10 px-2 py-1 text-xs text-[var(--color-text-muted)]"
                  >↩ {{ quotedText(m.quoted) }}</div>
                  <template v-if="INLINE_TYPES.has(m.type)">
                    <audio
                      v-if="mediaCache.get(m.id) && AUDIO_TYPES.has(m.type)"
                      :src="mediaCache.get(m.id).url"
                      controls
                      preload="metadata"
                      class="block h-12 w-72 max-w-full"
                    />
                    <img
                      v-else-if="mediaCache.get(m.id)"
                      :src="mediaCache.get(m.id).url"
                      :alt="m.body || m.type"
                      class="block cursor-pointer rounded-lg"
                      :class="m.type === 'sticker' ? 'h-32 w-32 object-contain' : 'max-h-80 min-w-[160px] max-w-full object-cover'"
                      @load="onInlineLoad"
                      @click="viewer = mediaCache.get(m.id)"
                    />
                    <button
                      v-else
                      v-lazy-media="m"
                      type="button"
                      class="flex max-w-full items-center justify-center rounded-lg bg-[var(--color-surface-raised)] px-3 text-center text-xs text-[var(--color-text-muted)]"
                      :class="m.type === 'sticker' ? 'h-32 w-32' : AUDIO_TYPES.has(m.type) ? 'h-12 w-72' : 'h-48 w-64'"
                      :disabled="!mediaFailed[m.id]"
                      @click="retryInline(m)"
                    >
                      <span v-if="mediaFailed[m.id]">⚠ Could not load<br />Tap to retry</span>
                      <span v-else class="animate-pulse">{{ AUDIO_TYPES.has(m.type) ? '🎤' : '🖼' }} Loading…</span>
                    </button>
                  </template>
                  <div v-else-if="mediaLabel(m)" class="text-xs font-semibold text-[var(--color-text-muted)]">{{ mediaLabel(m) }}</div>
                  <div v-if="MEDIA_TYPES.has(m.type) && !INLINE_TYPES.has(m.type)" class="mt-1 flex gap-1.5">
                    <button
                      type="button"
                      class="rounded-md bg-[var(--color-surface-raised)] px-2 py-0.5 text-xs font-semibold hover:bg-[var(--color-info)]/20 disabled:opacity-50"
                      :disabled="!!mediaBusy[m.id]"
                      @click="previewMedia(m, i)"
                    >
                      {{ mediaBusy[m.id] === 'preview' ? 'Loading…' : '👁 Preview' }}
                    </button>
                    <button
                      type="button"
                      class="rounded-md bg-[var(--color-surface-raised)] px-2 py-0.5 text-xs font-semibold hover:bg-[var(--color-info)]/20 disabled:opacity-50"
                      :disabled="!!mediaBusy[m.id]"
                      @click="downloadMedia(m, i)"
                    >
                      {{ mediaBusy[m.id] === 'download' ? 'Loading…' : '⬇ Download' }}
                    </button>
                    <button
                      v-if="mayPrint(m)"
                      type="button"
                      class="rounded-md bg-[var(--color-surface-raised)] px-2 py-0.5 text-xs font-semibold hover:bg-[var(--color-info)]/20 disabled:opacity-50"
                      :disabled="!!mediaBusy[m.id]"
                      @click="printMedia(m, i)"
                    >
                      {{ mediaBusy[m.id] === 'print' ? 'Loading…' : '🖨 Print' }}
                    </button>
                  </div>
                  <div v-if="m.body" class="whitespace-pre-wrap break-words" :class="INLINE_TYPES.has(m.type) && 'px-2 pt-1'">{{ m.body }}</div>
                  <div class="mt-0.5 text-right text-[10px] text-[var(--color-text-muted)]" :class="INLINE_TYPES.has(m.type) && 'px-1.5'">
                    {{ clock(m.timestamp) }}
                    <span
                      v-if="m.from_me && TICKS[m.status]"
                      class="ml-0.5 font-bold"
                      :class="m.status === 'read' ? 'text-[#34B7F1]' : m.status === 'failed' ? 'text-[var(--color-danger)]' : ''"
                      :title="m.status"
                    >{{ TICKS[m.status] }}</span>
                  </div>
                </div>
                <button
                  v-if="INLINE_TYPES.has(m.type) && mayPrint(m)"
                  type="button"
                  class="shrink-0 flex h-7 w-7 items-center justify-center rounded-full bg-[var(--color-surface-raised)] text-sm text-[var(--color-text-muted)] transition-opacity hover:text-[var(--color-text)] focus:opacity-100 group-hover:opacity-100"
                  :class="mediaBusy[m.id] ? 'animate-pulse opacity-100' : 'opacity-0'"
                  :disabled="!!mediaBusy[m.id]"
                  title="Print"
                  @click="printMedia(m, i)"
                >🖨</button>
                <button
                  v-if="canReply(m)"
                  type="button"
                  class="shrink-0 flex h-7 w-7 items-center justify-center rounded-full bg-[var(--color-surface-raised)] text-sm text-[var(--color-text-muted)] opacity-0 transition-opacity hover:text-[var(--color-text)] focus:opacity-100 group-hover:opacity-100"
                  title="Reply"
                  @click="startReply(m)"
                >↩</button>
                <button
                  v-if="canEdit(m)"
                  type="button"
                  class="shrink-0 flex h-7 w-7 items-center justify-center rounded-full bg-[var(--color-surface-raised)] text-sm text-[var(--color-text-muted)] opacity-0 transition-opacity hover:text-[var(--color-text)] focus:opacity-100 group-hover:opacity-100"
                  title="Edit (within 15 minutes of sending)"
                  @click="startEdit(m)"
                >✎</button>
                <button
                  v-if="canForward(m)"
                  type="button"
                  class="shrink-0 flex h-7 w-7 items-center justify-center rounded-full bg-[var(--color-surface-raised)] text-sm text-[var(--color-text-muted)] opacity-0 transition-opacity hover:text-[var(--color-text)] focus:opacity-100 group-hover:opacity-100"
                  title="Forward"
                  @click="openForward(m)"
                >↪</button>
              </div>
            </template>
          </div>

          <div v-if="editing || replyTo" class="shrink-0 flex items-center justify-between gap-3 bg-[var(--color-info)]/15 px-4 py-2 text-sm">
            <span class="min-w-0 truncate">
              <b>{{ editing ? '✎ Editing:' : '↩ Replying to:' }}</b> {{ editing ? editing.body : quotedText(replyTo) }}
            </span>
            <button type="button" class="shrink-0 font-bold text-[var(--color-danger)]" title="Cancel (Esc)" @click="cancelCompose">✕</button>
          </div>

          <div v-if="pendingFile && !editing" class="shrink-0 bg-[var(--color-info)]/15 px-4 py-2 text-sm">
            <div class="flex items-center justify-between gap-3">
              <span class="truncate">📎 {{ pendingFile.name }} ({{ fileSize(pendingFile.size) }}) — text below goes as the caption</span>
              <button type="button" class="font-bold text-[var(--color-danger)]" title="Remove" @click="pendingFile = null">✕</button>
            </div>
            <audio v-if="pendingPreview?.kind === 'audio'" :src="pendingPreview.url" controls class="mt-2 block h-12 w-72 max-w-full" />
            <button
              v-else-if="pendingPreview?.kind"
              type="button"
              class="mt-2 block max-w-full cursor-zoom-in overflow-hidden rounded-lg bg-[var(--color-surface)]"
              title="Click to enlarge"
              @click="viewer = pendingPreview"
            >
              <img
                v-if="pendingPreview.kind === 'image'"
                :src="pendingPreview.url"
                :alt="pendingPreview.filename"
                class="block max-h-48 max-w-full object-contain"
                @error="pendingPreview = null"
              />
              <video v-else-if="pendingPreview.kind === 'video'" :src="pendingPreview.url" muted preload="metadata" class="block max-h-48 max-w-full" />
              <!-- Clicks must reach the button, not the PDF viewer -->
              <iframe v-else :src="`${pendingPreview.url}#toolbar=0&navpanes=0`" :title="pendingPreview.filename" tabindex="-1" class="pointer-events-none block h-48 w-72 max-w-full bg-white" />
            </button>
          </div>

          <div class="shrink-0 flex flex-wrap gap-2 border-t border-[var(--color-border)] bg-[var(--color-surface)] px-3 pt-2">
            <button
              v-for="p in PRESETS"
              :key="p"
              type="button"
              class="rounded-full bg-[var(--color-surface-raised)] px-4 py-1.5 text-base font-semibold hover:bg-[var(--color-info)]/20"
              title="Insert text; Tab moves to the next blank"
              @click="insertPreset(p)"
            >{{ p.trim() }}</button>
          </div>

          <form class="shrink-0 flex items-end gap-2 bg-[var(--color-surface)] p-3" @submit.prevent="send">
            <button
              type="button"
              class="shrink-0 rounded-lg bg-[var(--color-surface-raised)] px-4 py-2 text-sm font-bold hover:bg-[var(--color-info)]/20 disabled:opacity-50"
              title="Attach file"
              :disabled="!!editing"
              @click="fileEl?.click()"
            >
              📎 Attach
            </button>
            <input ref="fileEl" type="file" class="hidden" @change="pickFile" />
            <div class="relative flex min-w-0 flex-1">
              <div
                v-if="suggestions.length"
                class="absolute bottom-full left-0 z-10 mb-2 max-w-full overflow-hidden rounded-lg bg-[var(--color-surface-raised)] shadow-xl"
              >
                <button
                  v-for="(text, i) in suggestions"
                  :key="text"
                  type="button"
                  tabindex="-1"
                  class="block w-full px-4 py-2 text-left text-base font-semibold hover:bg-[var(--color-info)]/20"
                  :class="suggestHit === i && 'bg-[var(--color-info)]/30'"
                  title="Tab inserts the first one; ↑ ↓ then Enter picks"
                  @mousedown.prevent
                  @click="pickSuggestion(i)"
                >{{ text.trim() }}</button>
              </div>
              <textarea
                ref="composerEl"
                v-model="draft"
                rows="1"
                placeholder="Type a message — Enter sends, Shift+Enter new line"
                class="max-h-40 min-h-[40px] w-full resize-none rounded-lg bg-[var(--color-bg)] px-3 py-2 text-[1.3671875rem] focus:bg-[var(--color-info)]/15 focus:outline-none"
                @input="updateSuggestions"
                @blur="typed = null"
                @click="typed = null"
                @keydown.enter.exact.prevent="onComposerEnter"
                @keydown.tab.exact="onComposerTab"
                @keydown.down.exact="moveSuggestion($event, 1)"
                @keydown.up.exact="moveSuggestion($event, -1)"
                @paste="onPaste"
              />
            </div>
            <button
              type="submit"
              :disabled="sending || (!draft.trim() && (editing || !pendingFile))"
              class="rounded-lg bg-[#25D366] px-5 py-2 text-sm font-bold text-black disabled:opacity-50"
            >
              {{ sending ? '…' : editing ? 'Save' : 'Send' }}
            </button>
          </form>
        </template>
      </section>
    </div>

    <!-- Forward picker -->
    <div
      v-if="forwarding"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
      @click.self="closeForward"
    >
      <div class="flex max-h-[85vh] w-full max-w-md flex-col overflow-hidden rounded-xl bg-[var(--color-surface)] shadow-xl">
        <div class="shrink-0 flex items-center justify-between border-b border-[var(--color-border)] px-4 py-3">
          <h2 class="font-bold">Forward message to</h2>
          <button class="rounded px-2 text-lg text-[var(--color-text-muted)] hover:text-[var(--color-text)]" @click="closeForward">✕</button>
        </div>
        <div class="shrink-0 border-b border-[var(--color-border)] px-4 py-2 text-xs text-[var(--color-text-muted)] truncate">
          {{ forwarding.body || mediaLabel(forwarding) || forwarding.type }}
        </div>
        <div class="shrink-0 p-3">
          <input
            ref="forwardSearchEl"
            v-model="forwardSearch"
            type="text"
            placeholder="Search chats and contacts"
            @keydown.down.prevent="moveHit('forward', 1)"
            @keydown.up.prevent="moveHit('forward', -1)"
            @keydown.enter.prevent="pickHit('forward')"
            class="w-full rounded-lg bg-[var(--color-bg)] px-3 py-2 text-sm focus:bg-[var(--color-info)]/15 focus:outline-none"
          />
        </div>
        <div ref="forwardListEl" class="min-h-0 flex-1 overflow-y-auto">
          <div v-if="!forwardChats.length" class="p-6 text-center text-sm text-[var(--color-text-muted)]">
            {{ forwardSearching ? `Searching ${forwardSearching}…` : forwardSearchError ? 'Not in the loaded chats' : 'No chats' }}
          </div>
          <label
            v-for="(c, i) in forwardChats"
            :key="c.id"
            :data-hit="i"
            class="flex cursor-pointer items-center gap-3 px-4 py-2 transition-colors"
            :class="[
              forwardPicks.includes(c.id) ? 'bg-[var(--color-success)]/20' : forwardHit !== i && 'hover:bg-[var(--color-surface-raised)]',
              forwardHit === i && 'bg-[var(--color-info)]/15',
            ]"
          >
            <input
              type="checkbox"
              class="h-4 w-4 accent-[#25D366]"
              :checked="forwardPicks.includes(c.id)"
              :disabled="!forwardPicks.includes(c.id) && forwardPicks.length >= MAX_FORWARD"
              @change="toggleForwardPick(c)"
            />
            <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[var(--color-surface-raised)] text-xs font-bold">
              {{ c.is_group ? '👥' : initials(c.name) }}
            </div>
            <span class="min-w-0 truncate text-sm font-semibold">{{ c.name }}</span>
            <span
              v-if="c.archived || c.is_new"
              class="shrink-0 rounded bg-[var(--color-surface-raised)] px-1.5 text-[10px] font-semibold uppercase text-[var(--color-text-muted)]"
            >{{ c.is_new ? 'New chat' : 'Archived' }}</span>
            <span v-if="c.number" class="ml-auto shrink-0 text-xs text-[var(--color-text-muted)]">+{{ c.number }}</span>
          </label>
          <div v-if="forwardSearching && forwardChats.length" class="p-3 text-center text-xs text-[var(--color-text-muted)] animate-pulse">Searching {{ forwardSearching }}…</div>
          <div v-else-if="forwardSearchError" class="p-3 text-center text-xs text-[var(--color-danger)]">{{ forwardSearchError }}</div>
        </div>
        <p v-if="forwardError" class="shrink-0 bg-[var(--color-danger)]/15 px-4 py-2 text-sm text-[var(--color-danger)]">{{ forwardError }}</p>
        <div class="shrink-0 flex items-center justify-between gap-3 border-t border-[var(--color-border)] px-4 py-3">
          <span class="truncate text-xs text-[var(--color-text-muted)]">
            {{ forwardPicks.length ? forwardNames : `Pick up to ${MAX_FORWARD} chats` }}
          </span>
          <button
            :disabled="!forwardPicks.length || forwardBusy"
            class="shrink-0 rounded-lg bg-[#25D366] px-4 py-2 text-sm font-bold text-black disabled:opacity-50"
            @click="sendForward"
          >
            {{ forwardBusy ? 'Forwarding…' : 'Forward ↪' }}
          </button>
        </div>
      </div>
    </div>

    <!-- Document Print window -->
    <div
      v-if="printTarget"
      class="fixed inset-0 z-[60] flex bg-black/60 p-2 md:p-6"
      @click.self="printTarget = null"
    >
      <div class="mx-auto h-full w-full max-w-6xl overflow-hidden rounded-xl shadow-xl">
        <DocumentPrint embedded :initial-file="printTarget" @close="printTarget = null" />
      </div>
    </div>

    <!-- Attachment preview -->
    <div
      v-if="viewer"
      class="fixed inset-0 z-50 flex flex-col bg-black/80 p-4"
      @click.self="viewer = null"
    >
      <div class="mx-auto flex w-full max-w-5xl shrink-0 items-center justify-between gap-3 pb-3 text-white">
        <span class="truncate text-sm font-semibold">{{ viewer.filename }}</span>
        <div class="flex shrink-0 gap-2">
          <button
            v-if="canPrintDocs && (viewer.kind === 'image' || viewer.kind === 'pdf')"
            class="rounded-lg bg-white/15 px-3 py-1.5 text-sm font-bold hover:bg-white/25"
            @click="printFile(viewer)"
          >🖨 Print</button>
          <button class="rounded-lg bg-[#25D366] px-3 py-1.5 text-sm font-bold text-black" @click="saveFile(viewer)">⬇ Download</button>
          <button class="rounded-lg bg-white/15 px-3 py-1.5 text-sm font-bold hover:bg-white/25" @click="viewer = null">✕ Close</button>
        </div>
      </div>
      <div class="mx-auto flex min-h-0 w-full max-w-5xl flex-1 items-center justify-center" @click.self="viewer = null">
        <img v-if="viewer.kind === 'image'" :src="viewer.url" :alt="viewer.filename" class="max-h-full max-w-full rounded-lg object-contain" />
        <video v-else-if="viewer.kind === 'video'" :src="viewer.url" controls autoplay class="max-h-full max-w-full rounded-lg" />
        <audio v-else-if="viewer.kind === 'audio'" :src="viewer.url" controls autoplay class="w-full max-w-md" />
        <iframe v-else-if="viewer.kind === 'pdf'" :src="viewer.url" :title="viewer.filename" class="h-full w-full rounded-lg bg-white" />
        <div v-else class="rounded-lg bg-[var(--color-surface)] p-6 text-center text-sm">
          No preview for {{ viewer.mimetype || 'this file type' }}. Use Download to open it.
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, shallowReactive, computed, watch, nextTick, onMounted, onUnmounted, defineAsyncComponent } from 'vue'
import { useRouter } from 'vue-router'
import { frappeGet, frappePost } from '../api.js'
import { getWhatsAppSessionId } from '../session.js'
import { canAccessRoute } from '../composables/usePermission.js'
import { initFrappeSocket } from '../services/frappeSocket.js'

const DocumentPrint = defineAsyncComponent(() => import('./DocumentPrint.vue'))

const API = 'ssplbilling.api.whatsapp_api'
// OpenWA allows this server about 1000 calls an hour, shared with bill sends and every open chat tab.
// The chat list poll (one call) doubles as the "anything new?" check: the open thread is re-read only
// when its chat's last-message time moves, plus a slow refresh for ticks, edits and deletions.
const CHATS_POLL_MS = 15000
// No key, click or scroll for this long: the operator has walked away, so poll much less
const IDLE_AFTER_MS = 3 * 60 * 1000
const CHATS_IDLE_POLL_MS = 60000
// Slow refresh of the open thread (receipts, edits); new messages arrive through the chat list poll
const THREAD_POLL_MS = 60000
// A chat opened from search may be past the loaded list, so nothing signals its new messages
const THREAD_UNLISTED_POLL_MS = 20000
// After a failed read, wait longer so a busy gateway can catch up instead of queueing more
const THREAD_RETRY_MS = 30000
// OpenWA answered 429 (too many requests): every poll waits this long, doubling while it repeats
const RATE_LIMIT_BACKOFF_MS = 60000
const RATE_LIMIT_BACKOFF_MAX_MS = 10 * 60 * 1000
const RATE_LIMIT_NOTICE = 'WhatsApp gateway is busy (too many requests). Retrying shortly…'
// Receipts (ticks) cost a second gateway call; refresh them on every Nth slow refresh only
const RECEIPTS_EVERY = 2
// With the OpenWA webhook on (SSPL WhatsApp Settings), the gateway pushes each message and tick over
// the realtime socket and polling only backs it up. Pushes count as flowing while one arrived this
// recently on a connected socket; a dropped socket, or no push for this long, returns to the normal
// rates. The last push time is kept per session across page loads, so a reload stays on the slow rates.
const LIVE_FRESH_MS = 6 * 60 * 60 * 1000
const LAST_PUSH_KEY = 'wb-wa-last-push'
// Ticks pushed for a message the thread has not read yet; kept until a read brings it, at most this many
const PENDING_ACKS_MAX = 200
const CHATS_LIVE_POLL_MS = 120000
const THREAD_LIVE_POLL_MS = 300000
// A burst of pushes (a forwarded album, a busy group) becomes one reload
const LIVE_DEBOUNCE_MS = 1000
const CHAT_EVENT = 'whatsapp_chat_event'
// OpenWA's body limit is 25mb by default and base64 adds a third
const MAX_FILE_BYTES = 16 * 1024 * 1024
// WhatsApp's own marks: one tick sent, two delivered, two blue read
const TICKS = { pending: '🕓', sent: '✓', delivered: '✓✓', read: '✓✓', failed: '⚠' }
// Message types that carry a downloadable attachment
const MEDIA_TYPES = new Set(['image', 'video', 'audio', 'voice', 'ptt', 'document', 'sticker'])
// Played inside the bubble instead of drawn
const AUDIO_TYPES = new Set(['audio', 'voice', 'ptt'])
// Drawn inside the bubble as WhatsApp Web does; the rest stay behind Preview / Download
const INLINE_TYPES = new Set(['image', 'sticker', ...AUDIO_TYPES])
// Each fetch makes OpenWA pull chat history with media, so only a couple run at once
const INLINE_CONCURRENCY = 2
// WhatsApp Web forwards one message to at most five chats; the server enforces the same
const MAX_FORWARD = 5
// WhatsApp stops accepting edits about 15 minutes after sending
const EDIT_WINDOW_SECONDS = 15 * 60
// Nothing left to forward or quote in these
const UNFORWARDABLE_TYPES = new Set(['revoked', 'call'])
// Document Print turns images into PDF by file extension, so images need one
const IMAGE_EXT_RE = /\.(jpe?g|png|webp|bmp|gif|tiff?)$/i
// Archived attachments come back without a type, so recognise the common ones by their first bytes
const MAGIC = [
  ['%PDF', 'application/pdf'],
  ['\xFF\xD8\xFF', 'image/jpeg'],
  ['\x89PNG', 'image/png'],
  ['GIF8', 'image/gif'],
  ['OggS', 'audio/ogg'],
]
const EXTENSIONS = {
  'application/pdf': 'pdf', 'image/jpeg': 'jpg', 'image/png': 'png', 'image/gif': 'gif', 'image/webp': 'webp',
  'video/mp4': 'mp4', 'audio/ogg': 'ogg', 'audio/mpeg': 'mp3', 'audio/mp4': 'm4a',
}

// Ready-made texts above the composer; the <...> parts are blanks the operator fills in
const PRESETS = ['Transferred : ', '<AMT> Scheduled on <Date>']
const BLANK_RE = /<(?:AMT|Date)>/

const router = useRouter()
// Print hands the attachment to Document Print, so only users who can open that page see it
const canPrintDocs = canAccessRoute('DocumentPrint')

const chats = ref([])
const search = ref('')
const newNumber = ref('')
const active = ref(null)
const messages = ref([])
const draft = ref('')
// { text, word, start, end }: the word just typed in the message box, or null
const typed = ref(null)
const suggestHit = ref(-1)
// Presets matching that word; none once the draft changes in any other way (sent, chat switched)
const suggestions = computed(() =>
  typed.value?.text === draft.value ? PRESETS.map((p) => presetMatch(p, typed.value)).filter(Boolean) : [],
)
const pendingFile = ref(null)
// { url, blob, mimetype, filename, kind } of pendingFile, the same shape the viewer takes
const pendingPreview = ref(null)
// { id, body } of the message the next send quotes
const replyTo = ref(null)
// { id, body, savedDraft } of the sent message being edited; savedDraft returns to the box afterwards
const editing = ref(null)
const error = ref('')
const loadingChats = ref(false)
const loadingThread = ref(false)
const sending = ref(false)
const starting = ref(false)
const threadEl = ref(null)
const composerEl = ref(null)
const fileEl = ref(null)
const viewer = ref(null)
// message id -> 'preview' | 'download' while its attachment is being fetched
const mediaBusy = ref({})
// message id -> { url, mimetype, filename, kind }; object URLs are revoked when the chat closes
const mediaCache = shallowReactive(new Map())
// message id -> true when an inline image could not be fetched
const mediaFailed = ref({})
// The message being forwarded, and the chats picked for it
const forwarding = ref(null)
const forwardSearch = ref('')
const forwardPicks = ref([])
// chat id -> name of each chat picked: one found by search may be in no loaded list later
const forwardPickNames = new Map()
const forwardBusy = ref(false)
const forwardError = ref('')
const forwardSearchEl = ref(null)
// File open in the Document Print window, or null
const printTarget = ref(null)

let chatsTimer = null
let threadTimer = null
// A slow answer for a chat the operator has already left must not overwrite the open one
let threadToken = 0
let unmounted = false
// Polls since the chat was opened, and whether the last thread read failed (slows the next poll)
let threadPolls = 0
let threadFailed = false
// The open chat's last-message time when its thread was last read; the chat list poll compares it
let threadStamp = 0
let lastInputAt = Date.now()
let socket = null
let lastPushAt = storedPushAt()
let pushTimer = null
const pushedChats = new Set()
const pendingAcks = new Map()
function storedPushAt() {
  try {
    const stored = JSON.parse(localStorage.getItem(LAST_PUSH_KEY) || 'null')
    return stored && stored.session_id === getWhatsAppSessionId() ? Number(stored.at) || 0 : 0
  } catch {
    return 0
  }
}
function notePush() {
  const now = Date.now()
  // One write a minute is plenty for a 6 hour window
  if (now - lastPushAt > 60000) {
    try {
      localStorage.setItem(LAST_PUSH_KEY, JSON.stringify({ session_id: getWhatsAppSessionId(), at: now }))
    } catch { /* storage full or blocked: the in-page time still works */ }
  }
  lastPushAt = now
}
const live = () => !!socket?.connected && Date.now() - lastPushAt < LIVE_FRESH_MS
const idle = () => Date.now() - lastInputAt > IDLE_AFTER_MS
function onUserInput() {
  const wasIdle = idle()
  lastInputAt = Date.now()
  // Back from idle: catch up now rather than at the end of the long idle wait
  if (wasIdle && !document.hidden) {
    loadChats()
    scheduleChatsPoll()
  }
}
// The message a failed thread read put in the error bar, so the next good read clears only that
let threadError = ''
// Texts shown at once with 🕓 and sent one after another in the background, so the operator can keep
// typing while the gateway delivers; a thread reload keeps them until the server has the real message
const outbox = []
let outboxSeq = 0
let outboxChain = Promise.resolve()
// Inline images load as they scroll into view
let inlineQueue = []
const inlineLoading = new Set()
let inlineRunning = 0
let lazyObserver = null
// Whether the thread was at the bottom before an image grew it
let pinnedToBottom = true

// chat id -> phone digits, or null when WhatsApp keeps it hidden. Chat ids are mostly @lid
// privacy ids whose digits are not the number, so the server looks the real one up
const chatPhones = shallowReactive(new Map())

const chatSubtitle = computed(() => {
  const c = active.value
  if (!c) return ''
  if (c.is_group) return 'Group'
  if (!chatPhones.has(c.id)) return '…'
  const phone = chatPhones.get(c.id)
  return phone ? `+${phone}` : 'Number hidden'
})

async function loadChatPhone(chat) {
  if (chat.is_group || chatPhones.has(chat.id)) return
  try {
    const phone = await frappeGet(`${API}.get_chat_phone`, { chat_id: chat.id, session_id: getWhatsAppSessionId() })
    chatPhones.set(chat.id, typeof phone === 'string' && phone ? phone : null)
  } catch {
    chatPhones.set(chat.id, null)
  }
}

const SEARCH_ALL_DELAY_MS = 400

// A search box over the loaded chats that also asks the server: first search_chats (chats past the
// loaded window, archived ones, a number with no chat yet), then search_contacts (contacts saved on
// the phone). Server hits follow the loaded matches, skipping any chat already among them.
function useChatSearch(query) {
  const hits = ref([])
  const hitsQuery = ref('')
  // What is being searched now: 'all chats' | 'saved contacts' | ''
  const searching = ref('')
  // Why a server-side search failed (gateway slow / session not ready); what was found still shows
  const failed = ref('')
  let timer = null
  let token = 0

  const results = computed(() => {
    const local = filterChats(query.value)
    if (!query.value.trim() || hitsQuery.value !== query.value) return local
    const seen = new Set(local.map((c) => c.id))
    return [...local, ...hits.value.filter((c) => !seen.has(c.id))]
  })

  // The same new chat can come from both searches: the contact's entry has the saved name, so it wins
  function merge(found, contacts) {
    const byId = new Map(found.map((c) => [c.id, c]))
    for (const c of contacts) if (!byId.has(c.id) || byId.get(c.id).is_new) byId.set(c.id, c)
    return [...byId.values()]
  }

  function stop() {
    clearTimeout(timer)
    token++
  }

  watch(query, (q) => {
    stop()
    failed.value = ''
    if (q.trim().length < 2) {
      searching.value = ''
      hits.value = []
      hitsQuery.value = ''
      return
    }
    const mine = token
    searching.value = 'all chats'
    timer = setTimeout(async () => {
      const params = { query: q, session_id: getWhatsAppSessionId() }
      try {
        const found = await frappeGet(`${API}.search_chats`, params)
        if (mine !== token) return
        hits.value = Array.isArray(found) ? found : []
        hitsQuery.value = q
        searching.value = 'saved contacts'
        const contacts = await frappeGet(`${API}.search_contacts`, params)
        if (mine !== token) return
        hits.value = merge(hits.value, Array.isArray(contacts) ? contacts : [])
      } catch (e) {
        if (mine === token) failed.value = `Could not search ${searching.value}: ${e.message || String(e)}`
      } finally {
        if (mine === token) searching.value = ''
      }
    }, SEARCH_ALL_DELAY_MS)
  })

  return { results, searching, failed, stop }
}

const { results: filteredChats, searching: searchingAll, failed: searchAllError, stop: stopSearch } = useChatSearch(search)
const { results: forwardChats, searching: forwardSearching, failed: forwardSearchError, stop: stopForwardSearch } = useChatSearch(forwardSearch)

// Arrow keys in a search box move a highlight through its results; Enter opens / ticks the highlighted chat
const chatHit = ref(-1)
const forwardHit = ref(-1)
const chatListEl = ref(null)
const searchEl = ref(null)
const forwardListEl = ref(null)
watch(search, () => { chatHit.value = -1 })
watch(forwardSearch, () => { forwardHit.value = -1 })

function moveHit(which, step) {
  const hit = which === 'chat' ? chatHit : forwardHit
  const list = which === 'chat' ? filteredChats.value : forwardChats.value
  if (!list.length) return
  hit.value = hit.value < 0 ? (step > 0 ? 0 : list.length - 1) : Math.min(list.length - 1, Math.max(0, hit.value + step))
  nextTick(() => {
    const box = which === 'chat' ? chatListEl.value : forwardListEl.value
    box?.querySelector(`[data-hit="${hit.value}"]`)?.scrollIntoView({ block: 'nearest' })
  })
}

function pickHit(which) {
  const list = which === 'chat' ? filteredChats.value : forwardChats.value
  const hit = which === 'chat' ? chatHit : forwardHit
  // Enter with no highlight takes the top result
  const c = list[hit.value < 0 ? 0 : hit.value]
  if (!c) return
  if (which === 'chat') openChat(c)
  else if (forwardPicks.value.includes(c.id) || forwardPicks.value.length < MAX_FORWARD) toggleForwardPick(c)
}

// Lowercase, no accents, single spaces, so "Ravi  Kumar" finds "ravi kumar"
function normalize(s) {
  return String(s || '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/\s+/g, ' ').trim()
}

// The chat's phone digits where the list shows them: a phone-based id, or a name that is the number
// ("+91 70700 22222", an unsaved contact). An @lid privacy id's digits are not a phone number.
function chatDigits(c) {
  if (!c.id.endsWith('@lid')) return c.id.split('@')[0]
  return /^[\d\s+()-]+$/.test(c.name || '') ? c.name.replace(/\D/g, '') : ''
}

function filterChats(query) {
  const q = normalize(query)
  if (!q) return sortChats(chats.value)
  // Match the number only when the query is a number: a digit inside a name ("Shop 2")
  // must not pull in every chat whose phone has a 2 in it
  const isNumber = /^[\d\s+()-]+$/.test(q)
  // "098765 43210" and "+91 98765 43210" both mean 9876543210; ids carry the country code, never a 0
  const digits = isNumber ? q.replace(/\D/g, '').replace(/^0+/, '') : ''
  return sortChats(chats.value.filter((c) => normalize(c.name).includes(q) || (digits && chatDigits(c).includes(digits))))
}

const forwardNames = computed(() =>
  forwardPicks.value.map(forwardName).join(', '),
)

function forwardName(id) {
  return forwardPickNames.get(id) || id.split('@')[0]
}

function sortChats(list) {
  return [...list].sort((a, b) => (b.pinned - a.pinned) || (b.timestamp - a.timestamp))
}

function initials(name) {
  return (name || '?').replace(/[^\p{L}\p{N} ]/gu, '').split(' ').filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase() || '#'
}

function preview(c) {
  if (c.last_message) return c.last_message
  // A saved contact with no chat yet: the number tells two contacts of the same name apart
  if (c.number) return `+${c.number}`
  return c.last_type && c.last_type !== 'text' ? `[${c.last_type}]` : ''
}

function toDate(ts) {
  return new Date((ts || 0) * 1000)
}

function clock(ts) {
  return ts ? toDate(ts).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' }) : ''
}

function isToday(ts) {
  return toDate(ts).toDateString() === new Date().toDateString()
}

// Time for today, date for past days (with the year when it is not this one); their time goes on the row below
function shortTime(ts) {
  if (!ts) return ''
  if (isToday(ts)) return clock(ts)
  const d = toDate(ts)
  const year = d.getFullYear() === new Date().getFullYear() ? undefined : 'numeric'
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year })
}

function dayLabel(m, prev) {
  if (!m.timestamp) return ''
  const day = toDate(m.timestamp).toDateString()
  if (prev?.timestamp && toDate(prev.timestamp).toDateString() === day) return ''
  return day === new Date().toDateString() ? 'Today' : toDate(m.timestamp).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
}

function mediaLabel(m) {
  if (m.type === 'text') return ''
  if (m.type === 'revoked') return '🚫 Message deleted'
  const icon = { image: '🖼', video: '🎬', audio: '🎵', voice: '🎤', document: '📄', sticker: '🏷', location: '📍', contact: '👤', call: '📞' }[m.type] || '•'
  return `${icon} ${m.media?.filename || m.type}`
}

function fileSize(bytes) {
  return bytes > 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.ceil(bytes / 1024)} KB`
}

function sniffMimetype(bytes) {
  const head = String.fromCharCode(...bytes.subarray(0, 4))
  if (head === 'RIFF' && String.fromCharCode(...bytes.subarray(8, 12)) === 'WEBP') return 'image/webp'
  if (String.fromCharCode(...bytes.subarray(4, 8)) === 'ftyp') return 'video/mp4'
  return MAGIC.find(([sig]) => head.startsWith(sig))?.[1] || 'application/octet-stream'
}

function previewKind(mimetype) {
  if (mimetype === 'application/pdf') return 'pdf'
  return ['image', 'video', 'audio'].find((k) => mimetype.startsWith(`${k}/`)) || ''
}

function clearMedia() {
  viewer.value = null
  mediaBusy.value = {}
  mediaFailed.value = {}
  inlineQueue = []
  inlineLoading.clear()
  for (const f of mediaCache.values()) URL.revokeObjectURL(f.url)
  mediaCache.clear()
}

async function fetchMedia(m, i) {
  if (mediaCache.has(m.id)) return mediaCache.get(m.id)
  const chatId = active.value.id
  // m.depth counts the copies the server hid (HD photo pairs); the index alone would fall short
  const qs = new URLSearchParams({ chat_id: chatId, message_id: m.id, depth: String(m.depth || messages.value.length - i), session_id: getWhatsAppSessionId() })
  const res = await fetch(`/api/method/${API}.get_chat_media?${qs}`)
  const json = await res.json().catch(() => ({}))
  if (!res.ok || json.exc) {
    // frappe.throw puts the readable text in _server_messages
    let msg = ''
    try { msg = JSON.parse(JSON.parse(json._server_messages)[0]).message } catch { /* fall through */ }
    throw new Error(msg || `Could not load the attachment (HTTP ${res.status})`)
  }
  const { data, filename } = json.message
  const bytes = Uint8Array.from(atob(data), (c) => c.charCodeAt(0))
  const mimetype = json.message.mimetype || sniffMimetype(bytes)
  const name = filename || m.media?.filename || `whatsapp-${m.type}-${m.timestamp || Date.now()}.${EXTENSIONS[mimetype] || 'bin'}`
  const blob = new Blob([bytes], { type: mimetype })
  const file = { url: URL.createObjectURL(blob), blob, mimetype, filename: name, kind: previewKind(mimetype) }
  // The operator may have switched chats while this downloaded
  if (active.value?.id !== chatId) {
    URL.revokeObjectURL(file.url)
    return null
  }
  mediaCache.set(m.id, file)
  return file
}

async function withMedia(m, i, mode, fn) {
  if (mediaBusy.value[m.id]) return
  mediaBusy.value = { ...mediaBusy.value, [m.id]: mode }
  try {
    const file = await fetchMedia(m, i)
    error.value = ''
    if (file) fn(file)
  } catch (e) {
    error.value = e.message || String(e)
  } finally {
    const { [m.id]: _, ...rest } = mediaBusy.value
    mediaBusy.value = rest
  }
}

function saveFile(file) {
  const a = document.createElement('a')
  a.href = file.url
  a.download = file.filename
  a.click()
}

// Images always print; documents only when PDF or image, or when the type is not known yet
function mayPrint(m) {
  if (!canPrintDocs) return false
  if (m.type === 'image') return true
  if (m.type !== 'document') return false
  const mime = m.media?.mimetype || ''
  return !mime || mime === 'application/pdf' || mime.startsWith('image/')
}

function printFile(file) {
  if (file.kind !== 'image' && file.kind !== 'pdf') {
    error.value = `${file.filename} is not a PDF or image, so it cannot be printed`
    return
  }
  let name = file.filename
  if (file.kind === 'image' && !IMAGE_EXT_RE.test(name)) name += `.${EXTENSIONS[file.mimetype] || 'jpg'}`
  else if (file.kind === 'pdf' && !/\.pdf$/i.test(name)) name += '.pdf'
  printTarget.value = new File([file.blob], name, { type: file.mimetype })
}

function printMedia(m, i) {
  return withMedia(m, i, 'print', printFile)
}

function previewMedia(m, i) {
  return withMedia(m, i, 'preview', (file) => { viewer.value = file })
}

function downloadMedia(m, i) {
  return withMedia(m, i, 'download', saveFile)
}

function queueInline(m) {
  if (mediaCache.has(m.id) || mediaFailed.value[m.id] || inlineLoading.has(m.id)) return
  inlineLoading.add(m.id)
  inlineQueue.push(m)
  pumpInline()
}

function pumpInline() {
  while (inlineRunning < INLINE_CONCURRENCY && inlineQueue.length) {
    const m = inlineQueue.shift()
    const i = messages.value.findIndex((x) => x.id === m.id)
    if (i < 0) {
      inlineLoading.delete(m.id)
      continue
    }
    const token = threadToken
    inlineRunning++
    fetchMedia(m, i)
      .catch(() => {
        if (token === threadToken) mediaFailed.value = { ...mediaFailed.value, [m.id]: true }
      })
      .finally(() => {
        inlineRunning--
        if (token === threadToken) inlineLoading.delete(m.id)
        pumpInline()
      })
  }
}

function retryInline(m) {
  const { [m.id]: _, ...rest } = mediaFailed.value
  mediaFailed.value = rest
  queueInline(m)
}

function onInlineLoad() {
  if (pinnedToBottom) scrollToBottom()
}

function onThreadScroll() {
  pinnedToBottom = nearBottom()
}

const vLazyMedia = {
  mounted(el, { value }) {
    lazyObserver ??= new IntersectionObserver((entries) => {
      for (const e of entries) {
        if (!e.isIntersecting) continue
        lazyObserver.unobserve(e.target)
        queueInline(e.target._lazyMessage)
      }
    })
    el._lazyMessage = value
    lazyObserver.observe(el)
  },
  updated(el, { value }) {
    el._lazyMessage = value
  },
  beforeUnmount(el) {
    lazyObserver?.unobserve(el)
  },
}

function nearBottom() {
  const el = threadEl.value
  return !el || el.scrollHeight - el.scrollTop - el.clientHeight < 80
}

async function scrollToBottom() {
  await nextTick()
  if (threadEl.value) threadEl.value.scrollTop = threadEl.value.scrollHeight
}

async function loadChats() {
  loadingChats.value = true
  try {
    chats.value = await frappeGet(`${API}.list_chats`, { session_id: getWhatsAppSessionId() })
    clearRateLimit()
    error.value = ''
    // A new message in the open chat (either side) moves its timestamp: re-read the thread now
    const open = active.value && chats.value.find((c) => c.id === active.value.id)
    if (open && open.timestamp > threadStamp && !loadingThread.value) {
      loadThread()
      scheduleThreadPoll()
    }
  } catch (e) {
    error.value = noteRateLimit(e) ? RATE_LIMIT_NOTICE : e.message || String(e)
  } finally {
    loadingChats.value = false
  }
}

// Gateway throttling: one shared backoff for the list and thread polls, cleared by the next good read
let rateLimitMs = 0
function noteRateLimit(e) {
  if (e?.status !== 429) return false
  rateLimitMs = Math.min(rateLimitMs ? rateLimitMs * 2 : RATE_LIMIT_BACKOFF_MS, RATE_LIMIT_BACKOFF_MAX_MS)
  return true
}
function clearRateLimit() {
  rateLimitMs = 0
  if (error.value === RATE_LIMIT_NOTICE) error.value = ''
}

async function loadThread({ scroll = false, receipts = true } = {}) {
  if (!active.value) return
  const token = threadToken
  // Taken before the read: a message that lands during it has a later time and still triggers a reload
  const listedStamp = chats.value.find((c) => c.id === active.value.id)?.timestamp || 0
  const stick = scroll || nearBottom()
  loadingThread.value = true
  try {
    const list = await frappeGet(`${API}.get_messages`, {
      chat_id: active.value.id,
      limit: 80,
      session_id: getWhatsAppSessionId(),
      receipts: receipts ? 1 : 0,
    })
    if (token !== threadToken) return
    // The listed time too, so a chat whose history comes back empty is not re-read on every poll
    threadStamp = Math.max(threadStamp, listedStamp, ...list.map((m) => m.timestamp || 0))
    if (!receipts) {
      // Polled without receipts: keep the ticks the last full read gave
      const known = new Map(messages.value.map((m) => [m.id, m.status]))
      for (const m of list) if (m.from_me && !m.status && known.get(m.id)) m.status = known.get(m.id)
    }
    // Ticks that were pushed before this read brought their message
    if (pendingAcks.size) {
      for (const m of list) {
        const status = pendingAcks.get(m.id)
        if (status === undefined) continue
        m.status = status
        pendingAcks.delete(m.id)
      }
    }
    messages.value = [...list, ...outbox.filter((o) => o.chat_id === active.value?.id)]
    clearRateLimit()
    threadFailed = false
    if (threadError && error.value === threadError) error.value = ''
    threadError = ''
    if (stick) scrollToBottom()
  } catch (e) {
    if (token === threadToken) {
      threadFailed = true
      threadError = noteRateLimit(e) ? RATE_LIMIT_NOTICE : e.message || String(e)
      error.value = threadError
    }
  } finally {
    if (token === threadToken) loadingThread.value = false
  }
}

function scheduleThreadPoll() {
  clearTimeout(threadTimer)
  if (unmounted || !active.value) return
  threadTimer = setTimeout(async () => {
    // A hidden tab reads nothing; onVisible() catches up when it is shown again
    if (!document.hidden) {
      threadPolls++
      await loadThread({ receipts: threadPolls % RECEIPTS_EVERY === 0 })
    }
    scheduleThreadPoll()
  }, threadPollDelay())
}

function threadPollDelay() {
  if (rateLimitMs) return Math.max(rateLimitMs, threadFailed ? THREAD_RETRY_MS : 0)
  if (threadFailed) return THREAD_RETRY_MS
  if (live()) return THREAD_LIVE_POLL_MS
  const listed = chats.value.some((c) => c.id === active.value?.id)
  return listed ? THREAD_POLL_MS : THREAD_UNLISTED_POLL_MS
}

// Back on the tab: refresh at once instead of waiting out the poll timers
async function onVisible() {
  if (document.hidden || unmounted) return
  pushedChats.clear()
  if (active.value) {
    clearTimeout(threadTimer)
    await loadThread()
    scheduleThreadPoll()
  }
  loadChats()
}

async function openChat(chat) {
  threadToken++
  threadPolls = 0
  threadFailed = false
  threadStamp = 0
  pendingAcks.clear()
  active.value = chat
  messages.value = []
  clearMedia()
  draft.value = ''
  pendingFile.value = null
  replyTo.value = null
  editing.value = null
  loadChatPhone(chat)
  await loadThread({ scroll: true })
  scheduleThreadPoll()
  composerEl.value?.focus()
  if (chat.unread) {
    chat.unread = 0
    frappePost(`${API}.mark_chat_read`, { chat_id: chat.id, session_id: getWhatsAppSessionId() }, { silent: true }).catch(() => {})
  }
}

function closeChat() {
  threadToken++
  clearTimeout(threadTimer)
  active.value = null
  messages.value = []
  replyTo.value = null
  editing.value = null
  clearMedia()
}

async function startChat() {
  starting.value = true
  try {
    const r = await frappeGet(`${API}.resolve_chat`, { phone: newNumber.value, session_id: getWhatsAppSessionId() })
    const existing = chats.value.find((c) => c.id === r.chat_id)
    newNumber.value = ''
    error.value = ''
    await openChat(existing || { id: r.chat_id, name: '+' + r.phone, is_group: false, unread: 0, timestamp: 0, last_message: '', pinned: false })
  } catch (e) {
    error.value = e.message || String(e)
  } finally {
    starting.value = false
  }
}

function pickFile(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (file) attachFile(file)
}

// Ctrl+V of a screenshot, copied image or copied file attaches it; plain text pastes as usual
function onPaste(event) {
  const data = event.clipboardData
  const file = data?.files?.[0]
  if (!file) return
  // Browsers name raw clipboard pictures "image.png"; a file copied from a folder keeps its own name
  const isRawImage = /^image\.\w+$/i.test(file.name) && file.type.startsWith('image/')
  // Excel and Word put a picture of the copied text beside the text; the text is what is wanted
  if (isRawImage && data.getData('text/plain').trim()) return
  event.preventDefault()
  attachFile(isRawImage ? new File([file], `pasted-${Date.now()}.${EXTENSIONS[file.type] || 'png'}`, { type: file.type }) : file)
}

function attachFile(file) {
  if (editing.value) {
    error.value = 'Finish or cancel the edit before attaching a file'
    return
  }
  if (file.size > MAX_FILE_BYTES) {
    error.value = `${file.name} is ${fileSize(file.size)}; the limit is ${fileSize(MAX_FILE_BYTES)}`
    return
  }
  error.value = ''
  pendingFile.value = file
  composerEl.value?.focus()
}

let pendingUrl = ''
function setPendingPreview(file) {
  if (pendingUrl) {
    if (viewer.value?.url === pendingUrl) viewer.value = null
    URL.revokeObjectURL(pendingUrl)
  }
  pendingUrl = file ? URL.createObjectURL(file) : ''
  pendingPreview.value = file
    ? { url: pendingUrl, blob: file, mimetype: file.type, filename: file.name, kind: previewKind(file.type) }
    : null
}
watch(pendingFile, setPendingPreview)

function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    // Strip the "data:<mime>;base64," prefix; OpenWA wants the bare payload
    reader.onload = () => resolve(String(reader.result).split(',', 2)[1] || '')
    reader.onerror = () => reject(reader.error)
    reader.readAsDataURL(file)
  })
}

function noteSent(chat, lastMessage) {
  if (!chats.value.some((c) => c.id === chat.id)) chats.value.unshift(chat)
  chat.last_message = lastMessage
  chat.timestamp = Math.floor(Date.now() / 1000)
}

function sendText(chat, text) {
  const quoted = replyTo.value
  replyTo.value = null
  const local = reactive({
    id: `local-${++outboxSeq}`,
    chat_id: chat.id,
    body: text,
    type: 'text',
    from_me: true,
    timestamp: Math.floor(Date.now() / 1000),
    author: '',
    media: null,
    quoted,
    status: 'pending',
  })
  outbox.push(local)
  messages.value = [...messages.value, local]
  draft.value = ''
  error.value = ''
  noteSent(chat, text)
  scrollToBottom()
  // Chained so a burst of replies reaches the customer in the order typed
  outboxChain = outboxChain.then(async () => {
    try {
      await frappePost(`${API}.send_chat_message`, {
        chat_id: chat.id, text, session_id: getWhatsAppSessionId(), quoted_message_id: quoted?.id || '',
      }, { silent: true })
      outbox.splice(outbox.indexOf(local), 1)
      local.status = 'sent'
      if (active.value?.id === chat.id) loadThread()
    } catch (e) {
      outbox.splice(outbox.indexOf(local), 1)
      local.status = 'failed'
      if (active.value?.id === chat.id) {
        error.value = e.message || String(e)
        if (!draft.value && !editing.value) {
          draft.value = text
          replyTo.value ??= quoted
        }
      }
    }
  })
}

// Selects the first unfilled blank at or after `from`, so typing replaces it
function selectBlank(from = 0) {
  const el = composerEl.value
  const hit = BLANK_RE.exec(draft.value.slice(from))
  if (!el || !hit) return false
  el.focus()
  el.setSelectionRange(from + hit.index, from + hit.index + hit[0].length)
  return true
}

// Goes in at the cursor, keeping whatever is already typed
async function insertPreset(preset, from, to) {
  const el = composerEl.value
  const start = from ?? el?.selectionStart ?? draft.value.length
  const end = to ?? el?.selectionEnd ?? start
  draft.value = draft.value.slice(0, start) + preset + draft.value.slice(end)
  await nextTick()
  if (selectBlank(start)) return
  el?.focus()
  el?.setSelectionRange(start + preset.length, start + preset.length)
}

function updateSuggestions(event) {
  const { value, selectionStart, selectionEnd } = event.target
  const word = /\p{L}{2,}$/u.exec(value.slice(0, selectionStart))
  suggestHit.value = -1
  typed.value = word && selectionStart === selectionEnd && !/^\p{L}/u.test(value.slice(selectionEnd))
    ? { text: value, word: word[0].toLowerCase(), start: word.index, end: selectionStart }
    : null
}

// The preset text to insert when one of its words starts with the typed word, else ''
function presetMatch(preset, { text, word, start }) {
  for (const m of preset.matchAll(/<[^>]*>|\p{L}+/gu)) {
    if (!m[0].toLowerCase().startsWith(word)) continue
    // "5000 sch": the amount is already typed, so its blank is left out
    const amountTyped = preset.slice(0, m.index).trim() === '<AMT>' && /\d\S*\s*$/.test(text.slice(0, start))
    return amountTyped ? preset.slice(m.index) : preset
  }
  return ''
}

function moveSuggestion(event, step) {
  const count = suggestions.value.length
  if (!count) return
  event.preventDefault()
  suggestHit.value = suggestHit.value < 0 ? (step > 0 ? 0 : count - 1) : (suggestHit.value + step + count) % count
}

function pickSuggestion(i) {
  const text = suggestions.value[i]
  const { start, end } = typed.value
  typed.value = null
  insertPreset(text, start, end)
}

// Enter sends as usual unless a suggestion was highlighted with the arrows
function onComposerEnter() {
  if (suggestions.value[suggestHit.value]) pickSuggestion(suggestHit.value)
  else send()
}

// Tab takes a suggestion, else walks through the blanks, and leaves the box as usual once none are left
function onComposerTab(event) {
  if (suggestions.value.length) {
    event.preventDefault()
    pickSuggestion(Math.max(0, suggestHit.value))
    return
  }
  if (selectBlank(event.target.selectionEnd) || selectBlank()) event.preventDefault()
}

function canReply(m) {
  return canForward(m)
}

function canEdit(m) {
  return m.from_me && m.type === 'text' && canForward(m) && Date.now() / 1000 - m.timestamp < EDIT_WINDOW_SECONDS
}

// A quoted attachment without a caption has no text, so name it when it is in the open thread
function quotedText(q) {
  if (q.body) return q.body
  const m = messages.value.find((x) => x.id === q.id)
  return (m && mediaLabel(m)) || '📎 Attachment'
}

function startReply(m) {
  stopEdit()
  replyTo.value = { id: m.id, body: m.body }
  composerEl.value?.focus()
}

async function startEdit(m) {
  if (sending.value) return
  stopEdit()
  editing.value = { id: m.id, body: m.body, savedDraft: draft.value }
  draft.value = m.body
  await nextTick()
  composerEl.value?.focus()
  composerEl.value?.setSelectionRange(draft.value.length, draft.value.length)
}

function stopEdit() {
  if (!editing.value) return
  draft.value = editing.value.savedDraft
  editing.value = null
}

function cancelCompose() {
  if (editing.value) stopEdit()
  else replyTo.value = null
  composerEl.value?.focus()
}

async function saveEdit() {
  const target = editing.value
  const text = draft.value.trim()
  if (sending.value || !active.value || !text) return
  if (text === target.body.trim()) {
    cancelCompose()
    return
  }
  const chat = active.value
  sending.value = true
  try {
    await frappePost(`${API}.edit_chat_message`, {
      chat_id: chat.id, message_id: target.id, text, session_id: getWhatsAppSessionId(),
    }, { silent: true })
    // The operator may have cancelled or switched chats meanwhile
    if (editing.value === target) stopEdit()
    if (active.value?.id !== chat.id) return
    error.value = ''
    const m = messages.value.find((x) => x.id === target.id)
    if (m) m.body = text
    loadThread()
  } catch (e) {
    error.value = e.message || String(e)
  } finally {
    sending.value = false
    composerEl.value?.focus()
  }
}

async function send() {
  if (editing.value) return saveEdit()
  const text = draft.value.trim()
  const file = pendingFile.value
  if (sending.value || !active.value || (!text && !file)) return
  const blank = BLANK_RE.exec(text)
  if (blank) {
    error.value = `Fill in ${blank[0]} before sending`
    selectBlank()
    return
  }
  const chat = active.value
  if (!file) {
    sendText(chat, text)
    composerEl.value?.focus()
    return
  }
  sending.value = true
  try {
    await frappePost(`${API}.send_chat_file`, {
      chat_id: chat.id,
      file_base64: await fileToBase64(file),
      mimetype: file.type || 'application/octet-stream',
      filename: file.name,
      caption: text,
      session_id: getWhatsAppSessionId(),
      quoted_message_id: replyTo.value?.id || '',
    }, { silent: true })
    draft.value = ''
    pendingFile.value = null
    replyTo.value = null
    error.value = ''
    noteSent(chat, text || `[${file.name}]`)
    loadThread({ scroll: true })
  } catch (e) {
    error.value = e.message || String(e)
  } finally {
    sending.value = false
    composerEl.value?.focus()
  }
}

function canForward(m) {
  return !!m.id && !m.id.startsWith('local-') && !UNFORWARDABLE_TYPES.has(m.type)
}

async function openForward(m) {
  forwarding.value = m
  forwardSearch.value = ''
  forwardPicks.value = []
  forwardError.value = ''
  await nextTick()
  forwardSearchEl.value?.focus()
}

function closeForward() {
  if (forwardBusy.value) return
  forwarding.value = null
}

function toggleForwardPick({ id, name }) {
  forwardPickNames.set(id, name)
  const picks = forwardPicks.value
  if (picks.includes(id)) forwardPicks.value = picks.filter((x) => x !== id)
  else if (picks.length < MAX_FORWARD) forwardPicks.value = [...picks, id]
}

async function sendForward() {
  const m = forwarding.value
  if (!m || !active.value || !forwardPicks.value.length || forwardBusy.value) return
  forwardBusy.value = true
  const targets = [...forwardPicks.value]
  // Lets the server find the message again if it has to resend it instead of forwarding
  const i = messages.value.findIndex((x) => x.id === m.id)
  try {
    const results = await frappePost(`${API}.forward_chat_message`, {
      from_chat_id: active.value.id,
      message_id: m.id,
      to_chat_ids: JSON.stringify(targets),
      depth: m.depth || (i < 0 ? messages.value.length : messages.value.length - i),
      session_id: getWhatsAppSessionId(),
    }, { silent: true })
    const failed = targets.filter((id) => results?.[id])
    const now = Math.floor(Date.now() / 1000)
    for (const id of targets.filter((t) => !failed.includes(t))) {
      const chat = chats.value.find((c) => c.id === id)
      if (chat) chat.timestamp = now
    }
    error.value = failed.length
      ? `Could not forward to ${failed.map(forwardName).join(', ')}: ${results[failed[0]]}`
      : ''
    forwardBusy.value = false
    forwarding.value = null
    if (active.value && targets.includes(active.value.id)) await loadThread({ scroll: true })
  } catch (e) {
    forwardError.value = e.message || String(e)
  } finally {
    forwardBusy.value = false
  }
}

function scheduleChatsPoll() {
  clearTimeout(chatsTimer)
  if (unmounted) return
  chatsTimer = setTimeout(async () => {
    if (!document.hidden) await loadChats()
    scheduleChatsPoll()
  }, rateLimitMs || (live() ? CHATS_LIVE_POLL_MS : idle() ? CHATS_IDLE_POLL_MS : CHATS_POLL_MS))
}

async function focusSearch() {
  // On a phone the list is hidden while a chat is open
  if (active.value && window.matchMedia('(max-width: 767px)').matches) closeChat()
  await nextTick()
  searchEl.value?.focus()
  // Selected, so a second F3 with an old query still in the box is typed over
  searchEl.value?.select()
}

function onKeydown(e) {
  if (e.key === 'F3') {
    if (forwarding.value || printTarget.value || viewer.value) return
    e.preventDefault()
    focusSearch()
    return
  }
  // Document Print handles its own Esc (closes its window)
  if (e.key !== 'Escape' || printTarget.value) return
  if (suggestions.value.length) typed.value = null
  else if (forwarding.value) closeForward()
  else if (viewer.value) viewer.value = null
  else if (editing.value || replyTo.value) cancelCompose()
  else if (active.value) closeChat()
}

// A push from the OpenWA webhook (see openwa_webhook): ids and a tick, never the message text
function onChatPush(data) {
  if (!data || data.session_id !== getWhatsAppSessionId()) return
  notePush()
  if (data.event === 'message.ack') {
    // A tick moves several times per message: set it in place, no reload
    if (data.chat_id !== active.value?.id || !TICKS[data.status]) return
    const m = messages.value.find((x) => x.id === data.message_id)
    if (m) m.status = data.status
    else if (data.message_id) {
      // Sent from here or a phone: its ack can beat the thread reload, which reads without receipts
      if (pendingAcks.size >= PENDING_ACKS_MAX) pendingAcks.delete(pendingAcks.keys().next().value)
      pendingAcks.set(data.message_id, data.status)
    }
    return
  }
  pushedChats.add(data.chat_id)
  clearTimeout(pushTimer)
  pushTimer = setTimeout(applyPushes, LIVE_DEBOUNCE_MS)
}

async function applyPushes() {
  if (unmounted || document.hidden) return // onVisible() reloads both when the tab is shown
  const ids = [...pushedChats]
  pushedChats.clear()
  if (active.value && ids.includes(active.value.id)) {
    // Ticks arrive as their own pushes, so skip the receipts lookup (a second gateway call)
    loadThread({ receipts: false })
    scheduleThreadPoll()
  }
  await loadChats()
  scheduleChatsPoll()
}

// Pushes sent while the socket was down are lost: catch up once it is back
function onReconnect() {
  if (unmounted || document.hidden) return // onVisible() catches up when the tab is shown
  onVisible()
  scheduleChatsPoll()
}

onMounted(async () => {
  initFrappeSocket().then((s) => {
    if (unmounted || !s) return
    socket = s
    socket.on(CHAT_EVENT, onChatPush)
    // The Manager's event: fires on each reconnect, not on the first connect (mount loads already)
    socket.io.on('reconnect', onReconnect)
  })
  window.addEventListener('keydown', onKeydown)
  document.addEventListener('visibilitychange', onVisible)
  for (const ev of ['keydown', 'pointerdown', 'wheel', 'touchstart']) window.addEventListener(ev, onUserInput, { passive: true })
  await loadChats()
  scheduleChatsPoll()
})

onUnmounted(() => {
  unmounted = true
  window.removeEventListener('keydown', onKeydown)
  document.removeEventListener('visibilitychange', onVisible)
  socket?.off(CHAT_EVENT, onChatPush)
  socket?.io.off('reconnect', onReconnect)
  clearTimeout(pushTimer)
  for (const ev of ['keydown', 'pointerdown', 'wheel', 'touchstart']) window.removeEventListener(ev, onUserInput)
  threadToken++
  clearTimeout(chatsTimer)
  clearTimeout(threadTimer)
  stopSearch()
  stopForwardSearch()
  lazyObserver?.disconnect()
  setPendingPreview(null)
  clearMedia()
})
</script>
