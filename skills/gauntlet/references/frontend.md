# Frontend: UI and UX in a real browser

Reading JSX is not seeing the screen. When the change touches UI, open it.

## When

- `detect` puts files in the `frontend` group, or
- a backend change alters what a screen receives (response shape, status values, error messages, timing).

At standard effort, open each changed screen once at head and check the console. At deep and full, run the whole procedure below.

## Browser

Use whatever browser tool you have, in config `browser.prefer` order: Claude in Chrome, a Playwright MCP server, a Chrome DevTools MCP server, an in-app browser pane. With none, fall back to a headless script:

```bash
npx playwright screenshot --viewport-size=1440,900 <url> head-desktop.png
```

If no browser is possible at all, say so under "not checked". Never claim a UI works from reading code.

## Serve the head (and the base)

1. Start the dev server from the **head worktree** with `commands.dev_server` or the detected `dev` script. Run it in the background and wait for the port.
2. Check the server points at local or mock backends. If it would hit production data or a shared environment, stop and ask.
3. At deep and full, start the base worktree on another port for side-by-side comparison.
4. Sign in only with test accounts from the repo's seeds, fixtures or example env files, or ones the user gives you. Never real credentials.
5. Stop every server you started before you finish.

## Find the changed screens

Map changed files to routes: router config, file-based routes (`pages/`, `app/`), and grep for where changed components render. If a component renders in many places, pick the most common one and the most constrained one (narrowest container). If the route needs data or a state that's hard to reach, ask the user for the path or a fixture.

## Procedure (each changed screen)

1. **Load** at head. Screenshot at each `browser.viewports` size (default desktop 1440x900, mobile 390x844). Do the same at base when comparing.
2. **Console and network:** errors and warnings, failed requests, requests that fire twice, and new requests in a loop.
3. **Exercise the change:** click through the new or changed interaction, then do it again with the keyboard only (Tab, Shift+Tab, Enter, Space, Escape, arrow keys).
4. **States:**
   - loading, empty, error;
   - one item and many items;
   - very long text and unbroken strings;
   - slow network (throttle where the tool allows);
   - double submit, and the back button mid-flow.
5. **Accessibility:**
   - every control has an accessible name;
   - visible focus, in a sensible order;
   - focus moves into and out of dialogs;
   - images have alt text;
   - roles match behavior (a clickable div is a finding);
   - contrast is readable;
   - the page works at 200% zoom.
6. **Responsive:** no horizontal scroll at mobile width, touch targets about 44px, nothing clipped or overlapping.
7. **Theme:** if the app has dark mode, check it. Colors hard-coded outside the theme tokens are findings.

Save screenshots to scratch and reference them by path in the report. Anchor UI findings to the code line that causes them.

## Bad UI and UX checklist

Flag what makes the screen worse than before, or worse than the rest of the app:

- **Consistency:** a new one-off component where the app has a house component; spacing, radius, font sizes or colors off the app's scale; icons from a different set.
- **Hierarchy:** the main action is not the most visible; too many equal-weight buttons; headings that don't match the content structure.
- **Feedback:** an action with no visible result; no loading state; errors that don't say what to do next; success that isn't confirmed.
- **Safety:** destructive actions with no confirm or undo; data lost on navigation; forms that clear on error.
- **Copy:** labels that name the code, not the user's task; vague buttons ("Submit", "OK") where a verb fits; messages that don't say who is affected or what happens.
- **Layout:** content jumps as data arrives; truncation that hides the information users need; overflow at realistic lengths.
- **Motion:** animations that delay the task or ignore reduced-motion settings.
- **Empty states:** a blank screen instead of one that explains and offers the next step.

Each UI finding still needs a concrete case: "at 390px wide the Save button is under the keyboard and unreachable (screenshot `head-mobile-checkout.png`)".
