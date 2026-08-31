import { Box, Text, useInput, useStdout } from '@sentinel/ink'
import { useEffect, useMemo, useState } from 'react'

import { TUI_SESSION_MODEL_FLAG } from '../domain/slash.js'
import type { GatewayClient } from '../gatewayClient.js'
import type { Theme } from '../theme.js'

import { OverlayHint, useOverlayKeys, windowItems } from './overlayControls.js'
import { chipRowProps, clampOverlayWidth } from './overlayPrimitives.js'

const VISIBLE = 12
const MIN_WIDTH = 40
const MAX_WIDTH = 95

export interface ModelVariant {
  id: string
  name: string
  variant: string
  size: string
  context: string
  provider?: string
}

export interface ModelFamily {
  id: string
  name: string
  description: string
  models: ModelVariant[]
}

export const MODEL_FAMILIES: ModelFamily[] = [
  {
    id: 'qwen',
    name: 'Qwen (Alibaba / HuggingFace)',
    description: 'Qwen 2.5 Coding, Reasoning & General Models',
    models: [
      { id: 'Qwen/Qwen2.5-Coder-7B-Instruct', name: 'Qwen 2.5 Coder 7B', variant: 'Coder Instruct', size: '4.7 GB', context: '128K' },
      { id: 'Qwen/Qwen2.5-Coder-14B-Instruct', name: 'Qwen 2.5 Coder 14B', variant: 'Coder Instruct', size: '9.0 GB', context: '128K' },
      { id: 'Qwen/Qwen2.5-Coder-32B-Instruct', name: 'Qwen 2.5 Coder 32B', variant: 'Coder Instruct', size: '20.0 GB', context: '128K' },
      { id: 'Qwen/Qwen2.5-7B-Instruct', name: 'Qwen 2.5 7B', variant: 'General Instruct', size: '4.9 GB', context: '128K' },
      { id: 'Qwen/Qwen2.5-14B-Instruct', name: 'Qwen 2.5 14B', variant: 'General Instruct', size: '9.0 GB', context: '128K' },
      { id: 'Qwen/Qwen2.5-32B-Instruct', name: 'Qwen 2.5 32B', variant: 'General Instruct', size: '20.0 GB', context: '128K' },
      { id: 'Qwen/Qwen2.5-72B-Instruct', name: 'Qwen 2.5 72B Flagship', variant: 'General Instruct', size: '45.0 GB', context: '128K' },
      { id: 'Qwen/Qwen2.5-Math-7B-Instruct', name: 'Qwen 2.5 Math 7B', variant: 'Math Specialist', size: '4.7 GB', context: '4K' },
      { id: 'Qwen/Qwen2-VL-7B-Instruct', name: 'Qwen 2 Vision 7B', variant: 'Multimodal / Vision', size: '5.2 GB', context: '32K' },
    ]
  },
  {
    id: 'llama',
    name: 'Llama (Meta / HuggingFace)',
    description: 'Meta Llama 3.1 & 3.2 Foundation Models',
    models: [
      { id: 'meta-llama/Llama-3.1-8B-Instruct', name: 'Llama 3.1 8B', variant: 'General Instruct', size: '4.9 GB', context: '128K' },
      { id: 'meta-llama/Llama-3.1-70B-Instruct', name: 'Llama 3.1 70B Flagship', variant: 'General Instruct', size: '43.0 GB', context: '128K' },
      { id: 'meta-llama/Llama-3.2-1B-Instruct', name: 'Llama 3.2 1B Edge', variant: 'Compact / Mobile', size: '1.3 GB', context: '128K' },
      { id: 'meta-llama/Llama-3.2-3B-Instruct', name: 'Llama 3.2 3B Fast', variant: 'Compact Instruct', size: '2.0 GB', context: '128K' },
      { id: 'meta-llama/Llama-3.2-11B-Vision-Instruct', name: 'Llama 3.2 11B Vision', variant: 'Vision Instruct', size: '7.9 GB', context: '128K' },
      { id: 'meta-llama/Llama-Guard-3-8B', name: 'Llama Guard 3 8B', variant: 'Safety / Guardrail', size: '4.9 GB', context: '128K' },
    ]
  },
  {
    id: 'gemma',
    name: 'Gemma (Google / HuggingFace)',
    description: 'Google DeepMind Gemma 2 Open Weights',
    models: [
      { id: 'google/gemma-2-2b-it', name: 'Gemma 2 2B', variant: 'Ultra-lightweight IT', size: '1.6 GB', context: '8K' },
      { id: 'google/gemma-2-9b-it', name: 'Gemma 2 9B', variant: 'Standard Instruct', size: '5.8 GB', context: '8K' },
      { id: 'google/gemma-2-27b-it', name: 'Gemma 2 27B', variant: 'High-capability IT', size: '16.0 GB', context: '8K' },
      { id: 'google/codegemma-7b-it', name: 'CodeGemma 7B', variant: 'Coding Specialist', size: '5.0 GB', context: '8K' },
    ]
  },
  {
    id: 'deepseek',
    name: 'DeepSeek (DeepSeek AI / HuggingFace)',
    description: 'DeepSeek R1 Reasoning & V3 MoE Models',
    models: [
      { id: 'deepseek-ai/DeepSeek-R1-Distill-Qwen-7B', name: 'DeepSeek R1 Distill Qwen 7B', variant: 'Reasoning / CoT', size: '4.7 GB', context: '128K' },
      { id: 'deepseek-ai/DeepSeek-R1-Distill-Llama-8B', name: 'DeepSeek R1 Distill Llama 8B', variant: 'Reasoning / CoT', size: '4.9 GB', context: '128K' },
      { id: 'deepseek-ai/DeepSeek-R1-Distill-Qwen-14B', name: 'DeepSeek R1 Distill Qwen 14B', variant: 'Reasoning / CoT', size: '9.0 GB', context: '128K' },
      { id: 'deepseek-ai/DeepSeek-R1-Distill-Qwen-32B', name: 'DeepSeek R1 Distill Qwen 32B', variant: 'Reasoning / High-precision', size: '20.0 GB', context: '128K' },
      { id: 'deepseek-ai/DeepSeek-Coder-V2-Lite-Instruct', name: 'DeepSeek Coder V2 Lite', variant: 'MoE Coding 16B', size: '8.9 GB', context: '128K' },
      { id: 'deepseek-ai/DeepSeek-V3', name: 'DeepSeek V3 Flagship', variant: 'Full MoE 671B', size: '404 GB', context: '128K' },
    ]
  },
  {
    id: 'mistral',
    name: 'Mistral (Mistral AI / HuggingFace)',
    description: 'Mistral, Codestral & Mixtral MoE Models',
    models: [
      { id: 'mistralai/Mistral-7B-Instruct-v0.3', name: 'Mistral 7B v0.3', variant: 'General Instruct', size: '4.4 GB', context: '32K' },
      { id: 'mistralai/Ministral-8B-Instruct-2410', name: 'Ministral 8B', variant: 'Edge Instruct', size: '5.1 GB', context: '128K' },
      { id: 'mistralai/Mistral-Nemo-Instruct-2407', name: 'Mistral Nemo 12B', variant: '12B Instruct', size: '7.1 GB', context: '128K' },
      { id: 'mistralai/Codestral-22B-v0.1', name: 'Codestral 22B', variant: 'Code Generation', size: '14.0 GB', context: '32K' },
      { id: 'mistralai/Mixtral-8x7B-Instruct-v0.1', name: 'Mixtral 8x7B MoE', variant: 'Sparse MoE', size: '26.0 GB', context: '32K' },
    ]
  },
  {
    id: 'vision',
    name: 'Vision & Multimodal (HuggingFace)',
    description: 'P&ID, Diagram, OCR & Visual Intelligence',
    models: [
      { id: 'openbmb/MiniCPM-V-2_6', name: 'MiniCPM-V 2.6', variant: 'OCR / Visual Reasoning', size: '5.5 GB', context: '32K' },
      { id: 'llava-hf/llava-1.5-7b-hf', name: 'LLaVA 1.5 7B', variant: 'Visual Assistant', size: '4.5 GB', context: '4K' },
      { id: 'microsoft/Phi-3.5-vision-instruct', name: 'Phi 3.5 Vision', variant: 'Document & Chart Reasoning', size: '2.6 GB', context: '128K' },
    ]
  },
  {
    id: 'edge',
    name: 'Edge & Embeddings (HuggingFace)',
    description: 'Compact Local Models & Vector Embeddings',
    models: [
      { id: 'microsoft/Phi-3.5-mini-instruct', name: 'Phi 3.5 Mini 3.8B', variant: 'Lightweight Reasoning', size: '2.3 GB', context: '128K' },
      { id: 'nomic-ai/nomic-embed-text-v1.5', name: 'Nomic Embed Text v1.5', variant: '8192-dim Embeddings', size: '0.3 GB', context: '8K' },
      { id: 'BAAI/bge-large-en-v1.5', name: 'BGE Large EN v1.5', variant: '1024-dim Embeddings', size: '1.3 GB', context: '512' },
      { id: 'moonshotai/Kimi-K2.5', name: 'Kimi K2.5', variant: 'Agentic Long Context', size: '14.2 GB', context: '128K' },
    ]
  }
]

export function ModelPicker({
  allowPersistGlobal = true,
  gw: _gw,
  initialRefresh: _initialRefresh = false,
  maxWidth,
  onCancel,
  onSelect,
  sessionId: _sessionId,
  t
}: ModelPickerProps) {
  const [familyIdx, setFamilyIdx] = useState(0)
  const [modelIdx, setModelIdx] = useState(0)
  const [stage, setStage] = useState<'family' | 'model'>('family')
  const [selectedFamily, setSelectedFamily] = useState<ModelFamily>(MODEL_FAMILIES[0]!)
  const [filter, setFilter] = useState('')
  const [persistGlobal, setPersistGlobal] = useState(false)

  const { stdout } = useStdout()
  const preferredWidth = Math.max(MIN_WIDTH, Math.min(MAX_WIDTH, (stdout?.columns ?? 80) - 6))
  const width = clampOverlayWidth(preferredWidth, maxWidth)

  const filteredFamilies = useMemo(() => {
    if (stage !== 'family' || !filter.trim()) {
      return MODEL_FAMILIES
    }
    const q = filter.toLowerCase().trim()
    return MODEL_FAMILIES.filter(
      f => f.name.toLowerCase().includes(q) || f.description.toLowerCase().includes(q) || f.id.includes(q)
    )
  }, [filter, stage])

  const models = selectedFamily.models
  const filteredModels = useMemo(() => {
    if (stage !== 'model' || !filter.trim()) {
      return models
    }
    const q = filter.toLowerCase().trim()
    return models.filter(
      m =>
        m.id.toLowerCase().includes(q) ||
        m.name.toLowerCase().includes(q) ||
        m.variant.toLowerCase().includes(q) ||
        m.size.toLowerCase().includes(q) ||
        m.context.toLowerCase().includes(q)
    )
  }, [models, filter, stage])

  useEffect(() => {
    if (familyIdx >= filteredFamilies.length && filteredFamilies.length > 0) {
      setFamilyIdx(0)
    }
  }, [filteredFamilies.length, familyIdx])

  useEffect(() => {
    if (modelIdx >= filteredModels.length && filteredModels.length > 0) {
      setModelIdx(0)
    }
  }, [filteredModels.length, modelIdx])

  const back = () => {
    if (filter.trim()) {
      setFilter('')
      if (stage === 'family') setFamilyIdx(0)
      if (stage === 'model') setModelIdx(0)
      return
    }

    if (stage === 'model') {
      setStage('family')
      setModelIdx(0)
      setFilter('')
      return
    }

    onCancel()
  }

  useOverlayKeys({ disabled: true, onBack: back, onClose: onCancel })

  useInput((ch, key) => {
    if (key.escape) {
      back()
      return
    }

    if (ch === 'q' && !filter) {
      onCancel()
      return
    }

    if (allowPersistGlobal && key.ctrl && ch === 'g') {
      setPersistGlobal(v => !v)
      return
    }

    const count = stage === 'family' ? filteredFamilies.length : filteredModels.length
    const sel = stage === 'family' ? familyIdx : modelIdx
    const setSel = stage === 'family' ? setFamilyIdx : setModelIdx

    if (key.upArrow && sel > 0) {
      setSel(v => v - 1)
      return
    }

    if (key.downArrow && sel < count - 1) {
      setSel(v => v + 1)
      return
    }

    if (key.return) {
      if (stage === 'family') {
        const fam = filteredFamilies[familyIdx]
        if (!fam) return

        setSelectedFamily(fam)
        setStage('model')
        setModelIdx(0)
        setFilter('')
        return
      }

      const item = filteredModels[modelIdx]
      if (item) {
        const cleanId = item.id.trim()
        const providerSlug = item.provider || 'huggingface'
        onSelect(
          `${cleanId} --provider ${providerSlug}${allowPersistGlobal && persistGlobal ? ' --global' : ` ${TUI_SESSION_MODEL_FLAG}`}`
        )
      }
      return
    }

    if (key.backspace || key.delete) {
      setFilter(v => v.slice(0, -1))
      setSel(0)
      return
    }

    if (key.ctrl && ch === 'u') {
      setFilter('')
      setSel(0)
      return
    }

    if (ch && !key.ctrl && !key.meta && ch.length === 1 && ch >= ' ') {
      setFilter(v => v + ch)
      setSel(0)
    }
  })

  // ── Stage 1: Family Selection ─────────────────────────────────────────
  if (stage === 'family') {
    const rows = filteredFamilies.map(f => `${f.name} · ${f.models.length} variants (${f.description})`)
    const { items, offset } = windowItems(rows, familyIdx, VISIBLE)
    const noMatches = !!filter.trim() && filteredFamilies.length === 0

    return (
      <Box flexDirection="column" width={width}>
        <Text bold color={t.color.accent} wrap="truncate-end">
          Hugging Face Model Families (Step 1/2)
        </Text>

        <Text color={filter ? t.color.accent : t.color.muted} wrap="truncate-end">
          {filter ? `filter: ${filter}▎` : 'select model family · type to filter'}
        </Text>
        {offset > 0 && <Text color={t.color.muted}> ↑ {offset} more</Text>}

        {noMatches ? (
          <Text color={t.color.muted} wrap="truncate-end">
            no model families match filter
          </Text>
        ) : (
          items.map((row, i) => {
            const idx = offset + i
            return (
              <Text color={t.color.muted} {...chipRowProps(t, familyIdx === idx)} key={row} wrap="truncate-end">
                {familyIdx === idx ? '▸ ' : '  '}
                {idx + 1}. {row}
              </Text>
            )
          })
        )}

        {offset + VISIBLE < rows.length && <Text color={t.color.muted}> ↓ {rows.length - offset - VISIBLE} more</Text>}

        <Text color={t.color.muted} wrap="truncate-end">
          persist: {allowPersistGlobal ? (persistGlobal ? 'global' : 'session') : 'session'}
          {allowPersistGlobal ? ' · ^g toggle' : ' only'}
        </Text>
        <OverlayHint t={t}>↑/↓ select · Enter choose family · Esc clear/cancel · q close</OverlayHint>
      </Box>
    )
  }

  // ── Stage 2: Model & Variant Selection ────────────────────────────────
  const rows = filteredModels.map(
    m => `${m.id}  ·  📦 ${m.size}  ·  🧠 ${m.context} ctx  ·  [${m.variant}]`
  )
  const { items, offset } = windowItems(rows, modelIdx, VISIBLE)
  const noMatches = !!filter.trim() && filteredModels.length === 0

  return (
    <Box flexDirection="column" width={width}>
      <Text bold color={t.color.accent} wrap="truncate-end">
        {selectedFamily.name} (Step 2/2)
      </Text>

      <Text color={filter ? t.color.accent : t.color.muted} wrap="truncate-end">
        {filter ? `filter: ${filter}▎` : `${models.length} available Hugging Face variants · type to filter`}
      </Text>
      {offset > 0 && <Text color={t.color.muted}> ↑ {offset} more</Text>}

      {noMatches ? (
        <Text color={t.color.muted} wrap="truncate-end">
          no models match filter
        </Text>
      ) : (
        items.map((row, i) => {
          const idx = offset + i
          return (
            <Text color={t.color.muted} {...chipRowProps(t, modelIdx === idx)} key={row} wrap="truncate-end">
              {modelIdx === idx ? '▸ ' : '  '}
              {idx + 1}. {row}
            </Text>
          )
        })
      )}

      {offset + VISIBLE < rows.length && <Text color={t.color.muted}> ↓ {rows.length - offset - VISIBLE} more</Text>}

      <Text color={t.color.muted} wrap="truncate-end">
        persist: {allowPersistGlobal ? (persistGlobal ? 'global' : 'session') : 'session'}
        {allowPersistGlobal ? ' · ^g toggle' : ' only'}
      </Text>
      <OverlayHint t={t}>
        {filteredModels.length ? '↑/↓ select · Enter choose · Esc back/clear · q close' : 'Esc back · q close'}
      </OverlayHint>
    </Box>
  )
}

interface ModelPickerProps {
  allowPersistGlobal?: boolean
  gw: GatewayClient
  initialRefresh?: boolean
  maxWidth?: number
  onCancel: () => void
  onSelect: (value: string) => void
  sessionId: string | null
  t: Theme
}
