---
name: vue-component-analysis
description: Analyze Vue 3 single-file components in client/src for structure, performance and reuse problems, and suggest concrete fixes. Use when asked to review, audit, optimize or refactor a .vue file or the views/components folders.
---

# Vue Component Analysis

Analyze one or more `.vue` files against this project's conventions (see `client/CLAUDE.md`) and report prioritized, concrete fixes.

## Workflow

1. **Scan first.** Run the checker on the target (a file or a folder):
   ```bash
   python3 .claude/skills/vue-component-analysis/scripts/check_vue.py client/src/views
   ```
   It flags mechanical issues with file:line references. Treat its output as leads, not verdicts.
2. **Read each flagged component** and confirm or dismiss every finding.
3. **Look for what a regex cannot see:**
   - Derived values computed in methods or templates instead of `computed()`
   - Work repeated per row/bar that could be computed once (e.g. a max over the whole list)
   - Watchers that refetch without debouncing on fast inputs (sliders, search)
   - Races where a slow, older response overwrites a newer one
   - Logic duplicated across views that belongs in a composable or `utils/`
   - Markup or styles duplicated from `App.vue` globals (`.card`, `.stat-card`, `.badge`)
   - Components over ~300 lines of template or script that should be split
4. **Report** using the format below. Do not edit files unless the user asks.

## Report format

```
## <Component>.vue
Score: <1-10> (10 = matches project conventions, nothing to fix)

### Must fix
- <file:line> <issue> -> <fix, with a short code snippet when useful>

### Should fix
- ...

### Reuse opportunities
- <what to extract> -> <composable/component name and where it would live>
```

Order findings by impact: correctness, then i18n and filter compliance, then performance, then style.

## Project rules the checker enforces

| Rule | Why |
|------|-----|
| Composition API `setup()`, no `data()`/`methods:` | Project standard; mixing APIs splits logic |
| API calls through `client/src/api.js` | One place for base URL and filter params |
| No `console.log` in views | Spams the console, leaks data |
| `v-for` keys are stable IDs, not `index` | Index keys break DOM reuse on reorder |
| User-facing text goes through `t()` | The app ships English and Japanese |
| Currency via `utils/currency.js` | Hardcoded `$` is wrong in JPY mode |
| `var` is not used | Function scoping causes redeclaration bugs |
