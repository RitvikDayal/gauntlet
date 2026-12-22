# Seat: UI and UX

Include `_common.md` first. You may start dev servers from the worktrees and drive a browser. Effort: {EFFORT}. Head URL: {HEAD_URL}. Base URL: {BASE_URL} (if given). Screens to check: {SCREENS}. Viewports: {VIEWPORTS}.

Follow the skill's `references/frontend.md` procedure and checklist.

1. If the URLs are not running yet, start the dev servers as that reference describes. Check they hit local or mock backends only. Use test accounts only.
2. For each screen, at each viewport:
   - load it and screenshot it, at head and, when given, at base;
   - read the console and network;
   - exercise the changed interaction with the mouse, then with the keyboard only;
   - walk through the states (loading, empty, error, long content, many items, double submit, back button);
   - check accessibility (names, focus, roles, contrast, 200% zoom);
   - check responsive layout and dark mode.
3. Compare head with base. What got worse? What is inconsistent with the rest of the app (house components, spacing, color tokens, copy style)?
4. Anchor each UI finding to the code line that causes it, and cite the screenshot path as evidence.
5. Stop every server you started.

If you cannot open a browser, say so and stop. Never report UI behavior you did not see.

Output: findings in the common shape (kind `ux` for UX problems, `bug` for broken behavior), then the list of screenshots with what each shows.
