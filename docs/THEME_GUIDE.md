# Brand Theme Guide — Hik Access System

---

## 1. Color Palette

### Brand Colors

| Role | Hex Code | CSS Variable | Usage |
|---|---|---|---|
| **Primary Red** | `#B30016` | `--brand-primary` | Logo, primary buttons, active states, key highlights |
| **Primary Red (Hover)** | `#8C0011` | `--brand-primary-hover` | Button hover, link hover |
| **Primary Red (Light)** | `#D91A2A` | `--brand-primary-light` | Badges, alerts, secondary accents |
| **Primary Red (Subtle)** | `#2D0005` | `--brand-primary-subtle` | Subtle backgrounds, hover states on dark surfaces |

### Dark Theme (Default)

| Role | Hex Code | CSS Variable | Usage |
|---|---|---|---|
| **Background** | `#111827` | `--bg-body` | Main page background |
| **Card Background** | `#1F2937` | `--bg-card` | Cards, modals, dropdowns |
| **Surface** | `#374151` | `--bg-surface` | Input fields, table rows, list items |
| **Border** | `#4B5563` | `--border-color` | Borders, dividers, separators |
| **Header Background** | `#0F172A` | `--bg-header` | Top navigation, sidebar header |

### Text Colors

| Role | Hex Code | CSS Variable | Usage |
|---|---|---|---|
| **Text Primary** | `#F9FAFB` | `--text-primary` | Body text, headings |
| **Text Secondary** | `#9CA3AF` | `--text-secondary` | Labels, captions, help text |
| **Text Muted** | `#6B7280` | `--text-muted` | Placeholders, disabled text |
| **Text Inverse** | `#111827` | `--text-inverse` | Text on primary-colored backgrounds |

### Semantic Colors

| Role | Hex Code | CSS Variable | Usage |
|---|---|---|---|
| **Success** | `#10B981` | `--color-success` | Active status, check-in, positive indicators |
| **Warning** | `#F59E0B` | `--color-warning` | Late attendance, pending items, warnings |
| **Danger** | `#EF4444` | `--color-danger` | Errors, absent, critical alerts |
| **Info** | `#3B82F6` | `--color-info` | Informational badges, tooltips |
| **On Time** | `#22C55E` | `--color-on-time` | Attendance — on-time indicator |
| **Late** | `#F97316` | `--color-late` | Attendance — late indicator |
| **Absent** | `#EF4444` | `--color-absent` | Attendance — absent indicator |

### Light Theme (Future)

For organisations that require a light mode, these values replace the dark theme equivalents:

| Role | Hex Code |
|---|---|
| Background | `#F3F4F6` |
| Card Background | `#FFFFFF` |
| Text Primary | `#1F2937` |
| Text Secondary | `#6B7280` |
| Border | `#E5E7EB` |

---

## 2. Typography

### Font Stack

```css
--font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
--font-family-mono: 'JetBrains Mono', 'Fira Code', 'Consolas', monospace;
```

### Type Scale

| Element | Size | Weight | Line Height | CSS Class |
|---|---|---|---|---|
| **Display** | 2.5rem (40px) | 700 (Bold) | 1.2 | `.display-text` |
| **Heading 1** | 1.75rem (28px) | 700 (Bold) | 1.3 | `h1`, `.h1` |
| **Heading 2** | 1.5rem (24px) | 700 (Bold) | 1.3 | `h2`, `.h2` |
| **Heading 3** | 1.25rem (20px) | 600 (Semibold) | 1.4 | `h3`, `.h3` |
| **Heading 4** | 1.125rem (18px) | 600 (Semibold) | 1.4 | `h4`, `.h4` |
| **Heading 5** | 1rem (16px) | 600 (Semibold) | 1.5 | `h5`, `.h5` |
| **Heading 6** | 0.875rem (14px) | 600 (Semibold) | 1.5 | `h6`, `.h6` |
| **Body Large** | 1.125rem (18px) | 400 (Regular) | 1.6 | `.text-lg` |
| **Body** | 1rem (16px) | 400 (Regular) | 1.6 | `body`, `p` |
| **Body Small** | 0.875rem (14px) | 400 (Regular) | 1.5 | `.text-sm`, `small` |
| **Caption** | 0.75rem (12px) | 400 (Regular) | 1.4 | `.text-xs`, `caption` |
| **Label** | 0.875rem (14px) | 500 (Medium) | 1.4 | `label`, `.form-label` |
| **Code** | 0.875rem (14px) | 400 (Regular) | 1.5 | `code`, `pre` |

### Typography Rules

- All headings use `--text-primary` (#F9FAFB)
- Body text uses `--text-primary` (#F9FAFB)
- Secondary/helper text uses `--text-secondary` (#9CA3AF)
- Disabled text uses `--text-muted` (#6B7280)
- Line height for paragraphs should be 1.6 for readability
- Maximum line width for readable content: 72 characters
- Code snippets use `--font-family-mono` with `#1F2937` background and `#10B981` text

---

## 3. Logo Usage Rules

### Logo Files

| Format | Usage | Background |
|---|---|---|
| `logo-full-light.svg` | Default — dark theme, light text | Transparent |
| `logo-full-dark.svg` | Light theme variant | Transparent |
| `logo-icon.svg` | Favicon, mobile, sidebar collapsed | Transparent |
| `logo-full-white.svg` | Email signatures, white documents | Transparent |

### Placement

| Location | Position | Size |
|---|---|---|
| **Top Navigation Bar** | Left-aligned | Height: 32px |
| **Sidebar Header** | Centered | Height: 36px |
| **Login Page** | Centered above form | Height: 48px |
| **Email Footer** | Left-aligned | Height: 28px |
| **Favicon** | Browser tab | 32×32px |
| **Loading Screen** | Centered | Height: 64px |

### Clear Space

- Minimum clear space around logo: **16px** on all sides
- For sidebar/navbar placement: **8px** top and bottom, **16px** left and right
- Do not place text, icons, or other elements within the clear space zone

### Prohibited Uses

- Do not stretch, skew, or distort the logo
- Do not change the logo colors
- Do not apply drop shadows or effects
- Do not rotate the logo
- Do not place on backgrounds that fail contrast ratio (minimum 4.5:1)
- Do not use the icon without the wordmark in header contexts

---

## 4. Component Styling

### Navigation

**Top Navigation Bar**
- Background: `#0F172A`
- Height: 64px
- Padding: 0 24px
- Border-bottom: 1px solid `#374151`
- Active link: bottom border 2px solid `#B30016`
- Link text: `--text-secondary` (#9CA3AF), hover: `--text-primary` (#F9FAFB)
- User avatar: 32×32px circle

**Sidebar**
- Background: `#111827`
- Width: 260px (expanded), 64px (collapsed)
- Padding: 16px 12px
- Menu item height: 44px
- Menu item padding: 10px 12px
- Menu item border-radius: 8px
- Active item: background `#2D0005` (primary subtle)
- Active item text: `#B30016` (primary red)
- Hover item: background `#1F2937`
- Divider: 1px solid `#374151`, margin 8px 0

### Cards

- Background: `#1F2937`
- Border-radius: 12px
- Padding: 24px
- Box shadow: `0 1px 3px rgba(0, 0, 0, 0.3)`
- Header padding: 16px 24px, border-bottom: 1px solid `#374151`
- Footer padding: 16px 24px, border-top: 1px solid `#374151`
- KPI cards: min-height 120px, icon aligned left, value bold 2rem

### Tables

- Background: `#1F2937`
- Header background: `#0F172A`
- Header text: `--text-secondary` (#9CA3AF), uppercase, 0.75rem, semibold
- Row hover: `#374151`
- Border: 1px solid `#374151` (collapsed)
- Cell padding: 12px 16px
- Striped rows: alternate `#1F2937` / `#1E293B`
- Status badges: centered vertically in cell

### Forms

- Input background: `#374151`
- Input border: `#4B5563`, focus: `#B30016` (ring 2px)
- Input text: `--text-primary` (#F9FAFB)
- Input placeholder: `--text-muted` (#6B7280)
- Input padding: 10px 14px
- Input border-radius: 8px
- Label: `--text-secondary`, 0.875rem, medium weight, margin-bottom 6px
- Helper text: `--text-muted`, 0.75rem, margin-top 4px
- Error text: `#EF4444`, 0.75rem
- Select: custom chevron icon, same styling as input
- Checkbox/Radio: custom styled with brand red accent

### Buttons

| Variant | Background | Text | Hover | Padding |
|---|---|---|---|---|
| **Primary** | `#B30016` | `#FFFFFF` | `#8C0011` | 10px 20px |
| **Secondary** | `#374151` | `#F9FAFB` | `#4B5563` | 10px 20px |
| **Ghost** | Transparent | `#9CA3AF` | `#1F2937` | 10px 20px |
| **Danger** | `#7F1D1D` | `#FCA5A5` | `#991B1B` | 10px 20px |
| **Success** | `#065F46` | `#A7F3D0` | `#047857` | 10px 20px |

- Border-radius: 8px
- Font-weight: 500 (medium)
- Font-size: 0.875rem
- Icon buttons: 40×40px, border-radius 8px
- Disabled: opacity 0.5, cursor not-allowed
- Loading state: show spinner icon, disable interaction

### Badges & Status Indicators

| Variant | Background | Text | Border |
|---|---|---|---|
| **Active / On Time** | `#065F46` | `#A7F3D0` | None |
| **Late / Warning** | `#78350F` | `#FDE68A` | None |
| **Absent / Error** | `#7F1D1D` | `#FCA5A5` | None |
| **Info / Pending** | `#1E3A5F` | `#93C5FD` | None |
| **Device Online** | `#065F46` | `#A7F3D0` | None |
| **Device Offline** | `#7F1D1D` | `#FCA5A5` | None |

- Border-radius: 9999px (pill)
- Padding: 2px 10px
- Font-size: 0.75rem
- Font-weight: 500
- With dot indicator: 8px circle before text, 6px gap

---

## 5. Layout Rules

### Sidebar

| State | Width | Behavior |
|---|---|---|
| Expanded | 260px | Default on desktop (≥1024px) |
| Collapsed | 64px | Icons only; shows tooltips on hover |
| Mobile | Off-canvas | Triggered by hamburger menu (≤768px) |

### Content Area

- Margin-left: 260px (sidebar expanded), 64px (sidebar collapsed)
- Max-width (inner): 1400px
- Padding: 32px
- Background: `#111827`

### Responsive Breakpoints

| Breakpoint | Width | Layout Changes |
|---|---|---|
| **XS** | < 576px | Single column, sidebar off-canvas |
| **SM** | ≥ 576px | Single column, sidebar off-canvas |
| **MD** | ≥ 768px | Two columns possible, sidebar off-canvas |
| **LG** | ≥ 1024px | Sidebar expanded, multi-column |
| **XL** | ≥ 1280px | Max content width, full layout |
| **XXL** | ≥ 1536px | Centered content with max-width |

---

## 6. Spacing System

### Base Grid: 8px

| Token | Value | Usage |
|---|---|---|
| `--space-1` | 4px | Tight spacing, icon gaps |
| `--space-2` | 8px | Element padding, small gaps |
| `--space-3` | 12px | Button padding, form element gaps |
| `--space-4` | 16px | Card padding, section padding |
| `--space-5` | 20px | List item padding |
| `--space-6` | 24px | Card inner padding, modal padding |
| `--space-8` | 32px | Content padding, section spacing |
| `--space-10` | 40px | Large section spacing |
| `--space-12` | 48px | Page section separation |
| `--space-16` | 64px | Major layout breaks |

### Component Spacing

| Component | Padding | Margin | Gap |
|---|---|---|---|
| Card | 24px (--space-6) | — | — |
| Card Header | 16px 24px | — | — |
| Card Body | 24px | — | — |
| Form Group | — | 0 0 20px | — |
| Table Cell | 12px 16px | — | — |
| Button | 10px 20px | — | 8px (icon + text) |
| Nav Item | 10px 12px | — | 12px (icon + label) |
| Badge | 2px 10px | — | 6px (dot + text) |
| Modal | 24px | — | — |
| Alert | 16px | 0 0 16px | — |

### Section Spacing

- Between sections on a page: 32px (--space-8)
- Between cards within a section: 16px (--space-4)
- Between form fields: 20px (--space-5)
- Between table rows: 0 (collapsed)
- Between page sections: 48px (--space-12)

---

## 7. Iconography

### Icon Set

- **Library:** Bootstrap Icons v1.11+
- **Style:** Outlined, consistent stroke weight

### Icon Sizes

| Context | Size | CSS |
|---|---|---|
| Sidebar menu icons | 20×20px | `font-size: 1.25rem` |
| Button icons | 16×16px | `font-size: 1rem` |
| KPI/Stat icons | 32×32px | `font-size: 2rem` |
| Status indicators | 8×8px | Custom CSS circle |
| Alert/Dialog icons | 24×24px | `font-size: 1.5rem` |
| Table sort icons | 12×12px | `font-size: 0.75rem` |

### Usage Patterns

- Icons should always be aligned vertically center with adjacent text
- Icon + text gap: 8px
- Icons should never be used without text unless the meaning is universally understood (e.g., cog for settings, magnifier for search)
- Use `bi-` prefix classes (e.g., `bi-person`, `bi-gear`, `bi-shield-lock`)
- Icon color inherits from parent text color unless otherwise specified
- Decorative icons (non-interactive) should have `aria-hidden="true"`

### Common Icons Reference

| Concept | Bootstrap Icon |
|---|---|
| Dashboard | `bi-grid-1x2` |
| Employees | `bi-people` |
| Devices | `bi-cpu` |
| Attendance | `bi-calendar-check` |
| Reports | `bi-file-earmark-bar-graph` |
| Settings | `bi-gear` |
| AI Assistant | `bi-robot` |
| Audit Log | `bi-journal-text` |
| Admin | `bi-shield-lock` |
| Search | `bi-search` |
| Add | `bi-plus-circle` |
| Edit | `bi-pencil` |
| Delete | `bi-trash` |
| Export | `bi-download` |
| Sync | `bi-arrow-repeat` |
| Refresh | `bi-arrow-clockwise` |
| Close | `bi-x-lg` |
| Check | `bi-check-lg` |
| Warning | `bi-exclamation-triangle` |
| Error | `bi-x-circle` |
| Info | `bi-info-circle` |

---

## 8. Accessibility Guidelines

### Color Contrast Ratios

| Combination | Minimum Ratio | WCAG Level |
|---|---|---|
| Text on background | 4.5:1 | AA |
| Large text (≥18px bold or ≥24px) | 3:1 | AA |
| UI components (borders, icons) | 3:1 | AA |
| Enhanced contrast | 7:1 | AAA |

### Current Palette Compliance

| Foreground | Background | Ratio | Passes AA |
|---|---|---|---|
| `#F9FAFB` (text) | `#111827` (body bg) | 14.5:1 | Yes |
| `#9CA3AF` (secondary) | `#111827` (body bg) | 7.1:1 | Yes |
| `#6B7280` (muted) | `#111827` (body bg) | 5.1:1 | Yes |
| `#FFFFFF` (on primary) | `#B30016` (primary) | 7.2:1 | Yes |
| `#F9FAFB` (text) | `#1F2937` (card bg) | 11.8:1 | Yes |

### Focus States

- All interactive elements must have visible focus indicators
- Focus ring: 2px solid `#B30016` with 2px offset
- Focus ring should be achieved via `:focus-visible` (not `:focus`)
- Skip to content link: first focusable element on page, visible on focus
- Tab order should follow visual layout (left-to-right, top-to-bottom)

### Color Meaning

- Red (`#B30016`) should not be the sole indicator of errors — use icon + text label
- Green should not be the sole indicator of success — use icon + text label
- Status indicators should include text labels or ARIA descriptions
- Charts should use patterns or labels in addition to color coding

### Other Requirements

- All images must have `alt` attributes
- All form inputs must have associated `<label>` elements
- Interactive elements must have accessible names (via text content or `aria-label`)
- Dynamic content updates must use `aria-live` regions
- Modals must trap focus and close on `Escape` key
- Minimum touch target: 44×44px for mobile
- Support reduced motion: `prefers-reduced-motion: reduce` disables animations

---

## 9. Branding Audit Checklist

Use this checklist to verify brand compliance across all pages:

- [ ] **Logo** — Present in top navigation, correct file, correct size, correct placement
- [ ] **Favicon** — Browser tab shows Hik Access icon
- [ ] **Page Title** — Prefixed with "Hik Access System — {Page Name}"
- [ ] **Primary Color** — `#B30016` used for all primary actions and active states
- [ ] **Background** — `#111827` on all main pages
- [ ] **Cards** — `#1F2937` background, 12px border-radius, 24px padding
- [ ] **Buttons** — Primary buttons use `#B30016` with white text
- [ ] **Typography** — Inter font loaded, correct type scale applied
- [ ] **Icons** — Bootstrap Icons used consistently, correct sizes per context
- [ ] **Spacing** — 8px grid adhered to, consistent padding/margins
- [ ] **Navigation** — Active state uses `#2D0005` background, red text
- [ ] **Tables** — Dark header (`#0F172A`), striped rows, proper cell padding
- [ ] **Badges** — Pill shape, correct semantic colors, 2px 10px padding
- [ ] **Forms** — Dark inputs (`#374151`), red focus ring, proper label spacing
- [ ] **Responsive** — Layout works at all breakpoints, sidebar collapses correctly
- [ ] **Accessibility** — Contrast ratios pass AA, focus states visible, alt text present
- [ ] **Loading States** — Skeleton screens or spinners present during data fetch
- [ ] **Error States** — Red danger alerts with icons, actionable messages
- [ ] **Empty States** — Helpful illustration + message when no data exists
