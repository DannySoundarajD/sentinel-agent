# Step-by-Step Fix Plan

## Current State
- ✅ Fresh build completed: 238ms (ui-tui/dist/entry.js)
- ✅ DARK_SEEDS has NEW colors (#38c6d9 cyan, #22323f steel, etc.)
- ✅ buildPalette() correctly uses DARK_SEEDS values
- ✅ DARK_THEME uses buildPalette(DARK_SEEDS, false)
- ✅ DEFAULT_THEME uses DARK_THEME for dark terminals
- ✅ branding.tsx uses t.color.primary/accent/border (NEW tokens)
- ✅ banner.ts uses c.primary/c.accent/c.border from colorize()

## Expected Rendering
If everything is wired correctly, you should see:
- **Logo (top)**: Cyan + cyan + steel (NEW palette)
- **TAG_FULL text**: Muted gray (NEW palette)
- **Banner rules**: Cyan (primary color, NEW)
- **System readouts**: GREEN "ISOLATED" + cyan MODEL + gray SESSION/PATH/TIMESTAMP
- **Counter cards**: Large cyan numbers + gray labels
- **Borders**: Steel gray (NEW)

## Actual Rendering (Per Your Report)
- Gold banner (OLD)
- Bronze border (OLD)
- Amber text (OLD)
- Only "ISOLATED" line is green (correct)

## Problem Analysis
**Most likely**: Old dist/entry.js is still cached or didn't fully rebuild

## Solution Sequence

### Phase 1: Verify Build is Fresh
1. Kill any running `python sentinel` or `node` processes
2. Run: `cd ui-tui && npm run build` again
3. Confirm output shows "done in XXXms"
4. **Take a screenshot of the TUI boot screen**
5. Report: Is it STILL gold, or did it change to cyan?

**If still gold after fresh build:**
→ There's a JS execution/caching issue
→ Try: Delete `ui-tui/dist/` entirely and rebuild
→ Try: Clear Node cache: `rm -r node_modules/.vite` (if using Vite) or `npm cache clean --force`
→ Restart TUI

**If changed to cyan:**
→ Problem was just stale build cache
→ Proceed with remaining phases

### Phase 2: Verify DARK_SEEDS → buildPalette → DARK_THEME Chain
If still seeing gold, I'll:
1. Add console.log to theme.ts to print actual color values
2. Verify DARK_SEEDS is loaded correctly
3. Verify buildPalette is using those values
4. Check if there's a dynamic theme override happening

### Phase 3: Verify Components Use Theme
If colors are right but not rendering, I'll:
1. Check if Banner is rendering logo() or something else
2. Check if SessionPanel is even visible
3. Check if there's an override in logo()/caduceus() functions

### Phase 4: Fix branding.tsx Banner Render
If banner is rendering old CADUCEUS instead of logo():
1. Replace old banner block-art with compact single-line nameplate
2. Move distillation column to SessionPanel hero section
3. Remove old branding elements

### Phase 5: Fix Distillation Column Rendering
If column looks wrong:
1. Verify ASCII art in banner.ts against spec
2. Fix width/height if truncated
3. Ensure cyan coloring is applied

### Phase 6: Fix Layout Grid
If icon/readouts are bleeding into tools list:
1. Create fixed-width left column for hero
2. Add proper spacing/padding
3. Fix PATH truncation/wrapping

## What To Do Right Now

**Immediate action:**
1. Open terminal in `D:\SIH2026\PS1\sentinel`
2. Run: `taskkill /F /IM python.exe 2>$null; cd ui-tui && npm run build`
3. Run: `python sentinel --tui --dev`
4. Wait 2-3 seconds for boot screen to render
5. **Take a screenshot**
6. **Paste the screenshot or describe what you see**

Then I'll know whether to proceed with code fixes or investigate further.
