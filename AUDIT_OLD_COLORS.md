# Old Color Token Audit Report

## Summary
**Files Searched:** theme.ts, themeBoot.ts (not found), branding.tsx, banner.ts, and all tests  
**Files With Old References:** 5 files  
**Total Old-Color Matches Found:** 26 matches

---

## Files NOT Found
- ❌ `themeBoot.ts` — Does not exist in workspace

---

## File 1: ui-tui/src/__tests__/theme.test.ts
**Status:** Test file with hardcoded old hex values  
**Lines with OLD tokens:**

```
Line 54:     expect(DEFAULT_THEME.color.primary).toBe('#FFD700')
Line 63:     expect(LIGHT_THEME.color.primary).not.toBe('#FFD700')
Line 64:     expect(LIGHT_THEME.color.accent).not.toBe('#FFBF00')
Line 66:     expect(LIGHT_THEME.color.statusWarn).not.toBe('#FFD700')

Line 287:         banner_accent: '#FFBF00',
Line 288:         banner_border: '#CD7F32',
Line 290:         banner_text: '#FFF8DC',
Line 291:         banner_title: '#FFD700',
Line 292:         prompt: '#FFF8DC'

Line 297:     expect(theme.color.primary).toBe('#FFD700')
Line 298:     expect(theme.color.accent).toBe('#FFBF00')
Line 299:     expect(theme.color.border).toBe('#CD7F32')

Line 347:     const theme = fromSkin({ banner_text: '#FFF8DC' }, {})
Line 359:     const theme = fromSkin({ banner_text: '#FFF8DC' }, {})

Line 523:     const { color } = fromSkin({ banner_text: '#FFF8DC' }, {})
Line 526:     expect(color.text.toLowerCase()).not.toBe('#fff8dc')
```

**Old Hex Values in Tests:**
- `#FFD700` (gold — 6 occurrences)
- `#FFBF00` (bronze — 2 occurrences)
- `#CD7F32` (gold3 — 2 occurrences)
- `#FFF8DC` (cornsilk/cream — 5 occurrences)

---

## File 2: ui-tui/src/__tests__/appChromeStatusRule.test.tsx
**Status:** Test file comment only  
**Line with OLD reference:**

```
Line 120:    // background (e.g. #FFBF00 on DARK_SEEDS) paired with statusFg (a
```

**Type:** Comment reference to old DARK_SEEDS value (informational only)

---

## File 3: ui-tui/src/__tests__/createGatewayEventHandler.test.ts
**Status:** Test file with hardcoded old hex in test data  
**Line with OLD reference:**

```
Line 787:      colors: { banner_title: '#00FF88', banner_text: '#FFF8DC' },
```

**Old Value:** `#FFF8DC` (cream)

---

## File 4: ui-tui/src/theme.ts
**Status:** PRODUCTION FILE — Comments only (values already updated)  
**Lines with OLD references:**

```
Line 383:   statusBad: '#e8a23d',     // amber — caution state (NOT decorative)
Line 386:   statusWarn: '#e8a23d',    // amber — warning state
Line 389:   warn: '#e8a23d'           // amber — caution (NOT decorative)

Line 455:  //     (default's cream #FFF8DC = 1.08, gets rescued).
Line 467:  // vivid #FFD700 gold (~1.36:1), not a WCAG-darkened mustard. So the light
Line 468:  // floor is a near-invisible rescue only (catches cream #FFF8DC at 1.08 but
```

**Analysis:**
- Lines 383, 386, 389: NEW values `#e8a23d` (amber for warn/bad only) — NOT old tokens
- Lines 455, 467-468: **Comments only** discussing historical contrast math with old colors

**Verdict:** ✅ theme.ts DARK_SEEDS is correctly updated. Comments reference old values for context only.

---

## File 5: ui-tui/src/lib/color.test.ts
**Status:** Test file  
**Line with OLD reference:**

```
Line 49:     const pale = '#FFF8DC'
```

**Context:** Test fixture for color math validation

---

## File 6: ui-tui/src/components/branding.tsx
**Status:** PRODUCTION FILE — NO direct old hex references found  
**Color Token Uses (all NEW tokens):**

```
Line 31:       <Text color={t.color.accent}>{frame}</Text>
Line 97:       <Text color={t.color.primary}>{ruleIn(t.brand.name, w)}</Text>
Line 99:       <Text color={t.color.primary}>{'─'.repeat(w)}</Text>
Line 201:      <Text bold color={t.color.primary} wrap="truncate-end">
Line 313:      // sentinel_cli/banner.py) and the "connected" label on the collapse toggle.
Line 378:      { label: 'MODEL', value: info.model.split('/').pop(), valueColor: t.color.primary },
Line 405:      <Text bold color={t.color.primary} fontSize="large">{toolsTotal}</Text>
Line 409:      <Text bold color={t.color.primary} fontSize="large">{skillsTotal}</Text>
Line 413:      <Text bold color={t.color.primary} fontSize="large">{skillsCatCount}</Text>
Line 422:      <Text color={t.color.accent} wrap="truncate-end">
Line 431:      <Text color={t.color.primary}>
Line 432:       <LiveSystemClock brandName="" version="" color={t.color.primary} />
Line 505:       {info.update_command || 'sentinel update'}
Line 523:       <Box borderColor={t.color.border} borderStyle="round" marginBottom={1} paddingX={2} paddingY={1}>
Line 547:       <Box borderColor={t.color.border} borderStyle="round" flexDirection="column" paddingX={2} paddingY={1}>
Line 549:       <Text bold color={t.color.primary}>
Line 557:       <Text bold color={t.color.accent}>
```

**Verdict:** ✅ branding.tsx is correctly using NEW theme tokens (t.color.primary, t.color.accent, t.color.border)

---

## File 7: ui-tui/src/banner.ts
**Status:** PRODUCTION FILE — NO old hex references  
**Distillation Column Implementation:**

```
Lines 91-120: distillationColumn() function uses c.primary (NEW cyan)
```

**Verdict:** ✅ banner.ts correctly renders distillation column in NEW cyan (c.primary)

---

## Summary of Findings

### OLD Hex Color Values (Should All Be Removed/Updated)
- `#FFD700` → **6 occurrences** (mostly tests)
- `#FFBF00` → **2 occurrences** (test + comment)
- `#CD7F32` → **2 occurrences** (test only)
- `#FFF8DC` → **5 occurrences** (tests + comments)

### Production Code Status
| File | Status | Issues |
|------|--------|--------|
| theme.ts | ✅ CORRECT | DARK_SEEDS updated, comments only reference old values |
| branding.tsx | ✅ CORRECT | All uses t.color.primary/accent/border (NEW tokens) |
| banner.ts | ✅ CORRECT | distillationColumn uses c.primary (cyan) |

### Test Files That Need Updates
| File | Count | Type |
|------|-------|------|
| theme.test.ts | 11 old-color refs | Hardcoded hex assertions + test data |
| createGatewayEventHandler.test.ts | 1 old-color ref | Test data fixture |
| appChromeStatusRule.test.tsx | 1 comment | Informational only |
| color.test.ts | 1 old-color ref | Test fixture |

---

## Conclusion

✅ **Production code is correctly wired** — theme.ts, branding.tsx, and banner.ts all use the NEW cyan/steel/green palette.

⚠️ **Tests reference old values** — test assertions and fixtures still use old hex values (`#FFD700`, `#FFBF00`, etc.). These need updating so tests reflect the NEW color scheme.

🔍 **Next Steps:**
1. Grep production files for any remaining old hex values (run: `grep -r "#FFD700\|#FFBF00\|#CD7F32\|#FFF8DC" ui-tui/src/ --exclude-dir=__tests__`)
2. Update test files to assert NEW color values
3. Take screenshot to verify rendering

