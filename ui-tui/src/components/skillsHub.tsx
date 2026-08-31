import { Box, Text, useInput, useStdout } from '@sentinel/ink'
import { useEffect, useMemo, useState } from 'react'

import type { GatewayClient } from '../gatewayClient.js'
import { rpcErrorMessage } from '../lib/rpc.js'
import type { Theme } from '../theme.js'

import { OverlayHint, useOverlayKeys, windowItems } from './overlayControls.js'
import { chipRowProps, clampOverlayWidth } from './overlayPrimitives.js'

const VISIBLE = 12
const MIN_WIDTH = 40
const MAX_WIDTH = 95

export interface StoreSkillItem {
  name: string
  description: string
  installed: boolean
  category: string
  path?: string
}

export function SkillsHub({ gw, maxWidth, onClose, t }: SkillsHubProps) {
  const [storeByCat, setStoreByCat] = useState<Record<string, StoreSkillItem[]>>({})
  const [selectedCat, setSelectedCat] = useState('')
  const [catIdx, setCatIdx] = useState(0)
  const [skillIdx, setSkillIdx] = useState(0)
  const [stage, setStage] = useState<'actions' | 'category' | 'skill'>('category')
  const [filter, setFilter] = useState('')
  const [info, setInfo] = useState<null | SkillInfo>(null)
  const [installing, setInstalling] = useState(false)
  const [installSuccess, setInstallSuccess] = useState('')
  const [err, setErr] = useState('')
  const [loading, setLoading] = useState(true)

  const { stdout } = useStdout()
  const terminalWidth = Math.max(1, (stdout?.columns ?? 80) - 6)
  const preferredWidth = Math.max(MIN_WIDTH, Math.min(MAX_WIDTH, terminalWidth))
  const width = clampOverlayWidth(preferredWidth, maxWidth)

  const refreshCatalog = () => {
    gw.request<{ categories?: Record<string, StoreSkillItem[]>; skills?: Record<string, any> }>('skills.manage', {
      action: 'list'
    })
      .then(r => {
        if (r?.categories) {
          setStoreByCat(r.categories)
        } else if (r?.skills) {
          const mapped: Record<string, StoreSkillItem[]> = {}
          for (const [c, items] of Object.entries(r.skills)) {
            mapped[c] = (items as any[]).map(item =>
              typeof item === 'string'
                ? { category: c, description: '', installed: false, name: item }
                : (item as StoreSkillItem)
            )
          }
          setStoreByCat(mapped)
        }
        setErr('')
        setLoading(false)
      })
      .catch((e: unknown) => {
        setErr(rpcErrorMessage(e))
        setLoading(false)
      })
  }

  useEffect(() => {
    refreshCatalog()
  }, [gw])

  const cats = Object.keys(storeByCat).sort()
  const filteredCats = useMemo(() => {
    if (stage !== 'category' || !filter.trim()) {
      return cats
    }
    const q = filter.toLowerCase().trim()
    return cats.filter(c => c.toLowerCase().includes(q))
  }, [cats, filter, stage])

  const currentSkills = selectedCat ? (storeByCat[selectedCat] ?? []) : []
  const filteredSkills = useMemo(() => {
    if (stage !== 'skill' || !filter.trim()) {
      return currentSkills
    }
    const q = filter.toLowerCase().trim()
    return currentSkills.filter(
      s => s.name.toLowerCase().includes(q) || (s.description && s.description.toLowerCase().includes(q))
    )
  }, [currentSkills, filter, stage])

  const currentSkillItem = filteredSkills[skillIdx] ?? currentSkills[skillIdx]
  const skillName = currentSkillItem?.name ?? ''

  useEffect(() => {
    if (catIdx >= filteredCats.length && filteredCats.length > 0) {
      setCatIdx(0)
    }
  }, [filteredCats.length, catIdx])

  useEffect(() => {
    if (skillIdx >= filteredSkills.length && filteredSkills.length > 0) {
      setSkillIdx(0)
    }
  }, [filteredSkills.length, skillIdx])

  const back = () => {
    if (filter.trim() && (stage === 'category' || stage === 'skill')) {
      setFilter('')
      if (stage === 'category') setCatIdx(0)
      if (stage === 'skill') setSkillIdx(0)
      return
    }

    if (stage === 'actions') {
      setStage('skill')
      setInfo(null)
      setErr('')
      setInstallSuccess('')
      setFilter('')
      return
    }

    if (stage === 'skill') {
      setStage('category')
      setSkillIdx(0)
      setFilter('')
      setInstallSuccess('')
      return
    }

    onClose()
  }

  const listStage = stage === 'category' || stage === 'skill'
  useOverlayKeys({ disabled: listStage || installing, onBack: back, onClose: onCancelWrapper })

  function onCancelWrapper() {
    onClose()
  }

  const inspect = (name: string) => {
    setInfo(null)
    setErr('')
    setInstallSuccess('')

    gw.request<{ info?: SkillInfo }>('skills.manage', { action: 'inspect', query: name })
      .then(r => setInfo(r?.info ?? { name, description: currentSkillItem?.description, category: selectedCat }))
      .catch((e: unknown) => setErr(rpcErrorMessage(e)))
  }

  const install = (name: string) => {
    setInstalling(true)
    setErr('')
    setInstallSuccess('')

    gw.request<{ installed?: boolean; name?: string }>('skills.manage', { action: 'install', query: name })
      .then(r => {
        if (r?.installed) {
          setInstallSuccess(`✓ Skill '${name}' installed and active!`)
          // Refresh store status
          refreshCatalog()
        }
      })
      .catch((e: unknown) => setErr(rpcErrorMessage(e)))
      .finally(() => setInstalling(false))
  }

  useInput((ch, key) => {
    if (installing) {
      return
    }

    if (stage === 'actions') {
      if (key.escape || (ch === 'q' && !filter)) {
        setStage('skill')
        setInfo(null)
        setErr('')
        setInstallSuccess('')
        setFilter('')
        return
      }

      if ((key.return || ch.toLowerCase() === 'x') && skillName) {
        install(skillName)
        return
      }

      if (ch.toLowerCase() === 'i' && skillName) {
        inspect(skillName)
        return
      }

      return
    }

    if (key.escape) {
      back()
      return
    }

    if (ch === 'q' && !filter) {
      onClose()
      return
    }

    const count = stage === 'category' ? filteredCats.length : filteredSkills.length
    const sel = stage === 'category' ? catIdx : skillIdx
    const setSel = stage === 'category' ? setCatIdx : setSkillIdx

    if (key.upArrow && sel > 0) {
      setSel(v => v - 1)
      return
    }

    if (key.downArrow && sel < count - 1) {
      setSel(v => v + 1)
      return
    }

    // Direct install hotkey 'x' from skill list
    if (stage === 'skill' && ch.toLowerCase() === 'x' && !filter) {
      const selectedSkill = filteredSkills[skillIdx]
      if (selectedSkill?.name) {
        setStage('actions')
        inspect(selectedSkill.name)
        install(selectedSkill.name)
      }
      return
    }

    if (key.return) {
      if (stage === 'category') {
        const cat = filteredCats[catIdx]
        if (!cat) return

        setSelectedCat(cat)
        setCatIdx(0)
        setSkillIdx(0)
        setFilter('')
        setStage('skill')
        return
      }

      const item = filteredSkills[skillIdx]
      if (item) {
        setStage('actions')
        inspect(item.name)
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

  if (loading) {
    return <Text color={t.color.muted}>loading skill store…</Text>
  }

  if (err && stage === 'category') {
    return (
      <Box flexDirection="column" width={width}>
        <Text color={t.color.label}>error: {err}</Text>
        <OverlayHint t={t}>Esc/q cancel</OverlayHint>
      </Box>
    )
  }

  if (!cats.length) {
    return (
      <Box flexDirection="column" width={width}>
        <Text color={t.color.muted}>no skills found in registry</Text>
        <OverlayHint t={t}>Esc/q cancel</OverlayHint>
      </Box>
    )
  }

  // ── Stage 1: Category Selection ─────────────────────────────────────────
  if (stage === 'category') {
    const rows = filteredCats.map(c => {
      const allInCat = storeByCat[c] ?? []
      const instCount = allInCat.filter(x => x.installed).length
      return `${c}  ·  ${allInCat.length} skills (${instCount} installed)`
    })
    const { items, offset } = windowItems(rows, catIdx, VISIBLE)
    const noMatches = !!filter.trim() && filteredCats.length === 0

    return (
      <Box flexDirection="column" width={width}>
        <Text bold color={t.color.accent} wrap="truncate-end">
          Sentinel Skill Store (skills.sh & Hub)
        </Text>

        <Text color={filter ? t.color.accent : t.color.muted} wrap="truncate-end">
          {filter ? `filter: ${filter}▎` : 'select category to install new skills · type to filter'}
        </Text>
        {offset > 0 && <Text color={t.color.muted}> ↑ {offset} more</Text>}

        {noMatches ? (
          <Text color={t.color.muted} wrap="truncate-end">
            no categories match filter
          </Text>
        ) : (
          items.map((row, i) => {
            const idx = offset + i
            return (
              <Text color={t.color.muted} {...chipRowProps(t, catIdx === idx)} key={row} wrap="truncate-end">
                {catIdx === idx ? '▸ ' : '  '}
                {idx + 1}. {row}
              </Text>
            )
          })
        )}

        {offset + VISIBLE < rows.length && <Text color={t.color.muted}> ↓ {rows.length - offset - VISIBLE} more</Text>}
        <OverlayHint t={t}>↑/↓ select · Enter open category · Esc clear/back · q close</OverlayHint>
      </Box>
    )
  }

  // ── Stage 2: Skills in Category ─────────────────────────────────────────
  if (stage === 'skill') {
    const rows = filteredSkills.map(s => {
      const badge = s.installed ? '[Installed]' : '[Available to Install]'
      const desc = s.description ? ` · ${s.description}` : ''
      return `${s.name}  ${badge}${desc}`
    })
    const { items, offset } = windowItems(rows, skillIdx, VISIBLE)
    const noMatches = !!filter.trim() && filteredSkills.length === 0

    return (
      <Box flexDirection="column" width={width}>
        <Text bold color={t.color.accent} wrap="truncate-end">
          Skill Store · {selectedCat}
        </Text>

        <Text color={filter ? t.color.accent : t.color.muted} wrap="truncate-end">
          {filter ? `filter: ${filter}▎` : `${currentSkills.length} skills available · type to filter · 'x' install`}
        </Text>
        {!currentSkills.length && !filter.trim() ? (
          <Text color={t.color.muted}>no skills in this category</Text>
        ) : null}
        {offset > 0 && <Text color={t.color.muted}> ↑ {offset} more</Text>}

        {noMatches ? (
          <Text color={t.color.muted} wrap="truncate-end">
            no skills match filter
          </Text>
        ) : (
          items.map((row, i) => {
            const idx = offset + i
            const sItem = filteredSkills[idx]
            const color = sItem?.installed ? t.color.muted : t.color.accent

            return (
              <Text color={color} {...chipRowProps(t, skillIdx === idx)} key={row} wrap="truncate-end">
                {skillIdx === idx ? '▸ ' : '  '}
                {idx + 1}. {row}
              </Text>
            )
          })
        )}

        {offset + VISIBLE < filteredSkills.length && (
          <Text color={t.color.muted}> ↓ {filteredSkills.length - offset - VISIBLE} more</Text>
        )}
        <OverlayHint t={t}>
          {filteredSkills.length
            ? '↑/↓ select · Enter details · x install · Esc back · q close'
            : 'Esc back · q close'}
        </OverlayHint>
      </Box>
    )
  }

  // ── Stage 3: Skill Details & Install Screen ──────────────────────────────
  const isInstalled = Boolean(info?.installed || currentSkillItem?.installed)

  return (
    <Box flexDirection="column" width={width}>
      <Text bold color={t.color.accent} wrap="truncate-end">
        {info?.name ?? skillName}
      </Text>

      <Text color={t.color.muted} wrap="truncate-end">
        Category: {info?.category ?? selectedCat}  ·  Status: {isInstalled ? '✓ Installed & Active' : '⤓ Available in Store'}
      </Text>

      {info?.description ? (
        <Box marginY={1}>
          <Text color={t.color.text}>{info.description}</Text>
        </Box>
      ) : null}

      {info?.path ? (
        <Text color={t.color.muted} wrap="truncate-end">
          Path: {info.path}
        </Text>
      ) : null}

      {installSuccess ? (
        <Text bold color="green" wrap="truncate-end">
          {installSuccess}
        </Text>
      ) : null}

      {err ? (
        <Text bold color={t.color.label} wrap="truncate-end">
          Error: {err}
        </Text>
      ) : null}

      {installing ? (
        <Text bold color={t.color.accent} wrap="truncate-end">
          ⏳ Installing skill '{skillName}' into Sentinel...
        </Text>
      ) : null}

      <OverlayHint t={t}>
        {isInstalled
          ? 'x/Enter reinstall · Esc back · q close'
          : 'x/Enter INSTALL SKILL · Esc back · q close'}
      </OverlayHint>
    </Box>
  )
}

interface SkillInfo {
  category?: string
  description?: string
  name?: string
  path?: string
  installed?: boolean
}

interface SkillsHubProps {
  gw: GatewayClient
  maxWidth?: number
  onClose: () => void
  t: Theme
}
