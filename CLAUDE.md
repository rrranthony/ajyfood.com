# ajyfood.com — Claude Code notes

Recipes are markdown files (`recipes.md/`) built into a static site in `_site/`
by `build.py`, deployed to S3 by a GitHub Action on push. `_site/` is not
committed; the Action builds it fresh (local preview: see "Site and deploy
notes"). **The site is public** — kid ratings and anything
family-specific must never appear in rendered pages.

## Reference docs
- Style guide: `docs/style-guide.md`
- Tag taxonomy: `docs/tag-taxonomy.md` (not written yet)
- Shelf-life table: `docs/shelf-life.md` (not written yet)
- Open threads and decisions: `../project-tracker.md` (outside the repo)

Keep this file short; it is the index. Conventions go in `docs/style-guide.md`,
reference material in `docs/`, open threads in the tracker.

## Recipe intake
When a recipe arrives (PDF, link, screenshot, or pasted text) with no other
instruction, treat it as an intake and start without asking:
1. Read `docs/style-guide.md` and `recipes.md/TEMPLATE.md` first.
2. Check `recipes.md/` for a similar recipe. If one exists, ask whether to update
   it or add a new one.
3. Draft the recipe in house format, with the file name from the style guide.
4. Check the scaled amounts (see "Quantity buttons"), then show the draft and a "what changed" list: skipped items, substitutions,
   merged or split steps, unit conversions, and anything inferred.
   Always paste the full recipe markdown in a code block in chat (the owner
   often reviews from a phone), and again after every revision. This is for the
   recipe only; style-guide and other changes get a short summary instead.
5. Apply tweaks given in plain language.
6. Only on explicit approval: commit ("Add <Title> recipe", or "Update <Title>
   recipe" for edits), push (see "Git: work in a cloud clone"),
   then check the live page.
- If a link can't be read, ask for a screenshot.
- No tags or frontmatter until the taxonomy and frontmatter decisions are made
  (`project-tracker.md` threads 1 and 2).
- If a new convention gets agreed during intake, update `docs/style-guide.md` in
  the same commit.
- Checking the live page: the sandbox can't reach ajyfood.com, so open
  `https://ajyfood.com/recipes/<slug>` in the built-in browser pane and read the
  text. Right after a push it shows a raw S3 "Access Denied" until the deploy
  Action finishes (about a minute in practice), so wait and reload. If it's still
  denied after a few minutes, ask the owner to check the Action run; github.com
  isn't approved in the browser pane.

## Recipe Table view (proof of concept: Brownies only)
- A recipe gets a "View as Recipe Table" toggle when `recipes.md/<slug>.table`
  exists. `build.py` puts both views in the page and the button swaps them (no
  reload). Phones in portrait get a "turn sideways" hint instead of the table.
- `.table` format: unindented `prep: ...` lines (oven, pan) are full-width rows,
  shown where they appear, usually first. The one other unindented line is the
  final step; each step's inputs are indented 2 spaces under it, in row order. A
  line with children is a step, `Action | detail` (detail optional). A line
  without children is an ingredient row, copied word for word from the recipe's
  Ingredients. An ingredient split across steps gets one row per portion
  ("1/4 cup water", "3 tablespoons water").
- The table abbreviates tablespoon/teaspoon to tbsp/tsp; the recipe itself doesn't.
- The build prints a WARNING when a table row isn't in the recipe's Ingredients
  (e.g. unlisted water), an ingredient has no row, or a single row's amount
  differs from the recipe. Run `python3 build.py` before pushing a recipe or
  table change and fix any warning.

## Quantity buttons (1/2× to 4×)
- `scale.py` works out every scaled amount at build time; the page script only
  swaps text. Its docstring says what scales. The choice is kept in `?x=4` (`?x=0.5`
  for half). Half batches of 9x13 and 8x8 pans suggest a pan (`HALF_PANS`).
- Goal (owner, 2026-12-22): scaling should feel taken care of. Convert or hint
  whatever a cook would otherwise have to work out, quietly; no extra UI or
  warnings. 1× stays exactly as written. Never swap a unit: keep the recipe's
  unit and add the conversion in parentheses.
  Recipe Table view scales too; Split view has no buttons.
- **Every new or edited recipe:** run `python3 scale.py <slug>`, read each line
  at 1/2× and 4×, and fix what's wrong (wording or `scale.py`) before asking for approval. An amount in a step needs a unit
  ("2 of the eggs" won't scale); phrase per-item amounts as "per ...".

## Grocery list and ingredient checklists
- `groceries.html` adds up chosen recipes by store section. Recipe pages get these
  buttons: "Grocery list" (check what you have, add the rest) and "Check off"
  (getting ingredients out). `grocery.py` reads ingredient lines at build time;
  `grocery.js` does the adding, rounding up to packages, and both pages' behavior.
- `grocery-items.txt` is the catalog: store name, section (in store order) and
  package size per ingredient. Its header explains the format. Package sizes are
  estimates; correct them there.
- **Every new or edited recipe:** `python3 build.py` prints a WARNING for an
  ingredient the catalog doesn't know or can't convert. Add or fix its line, then
  check with `python3 grocery.py <slug>`. A line naming several things to buy
  goes in `SEVERAL` in `grocery.py`.
- Lists are saved in the visitor's browser only (localStorage), so they don't
  follow from laptop to phone. Checked-off "Check off" items last until the tab closes.

## Measuring cups & spoons button
- Recipe pages have an optional "Measuring cups & spoons" list of the measuring tools to get
  out first, above the Ingredients heading (owner: inside it, it read as part of the
  ingredient list). `measure.py` works it out at build time from the
  Ingredients and Steps, for each quantity button; its docstring has the rules
  (liquid measuring cup from 1/4 cup, butter left out, which sizes the owner has).
- Recipes with nothing measured get no button. Split view leaves it out.
- **Every new or edited recipe:** check with `python3 measure.py <slug>`. A new
  pourable ingredient goes in `LIQUIDS` in `measure.py`.

## Showcase log
When a visible change ships, even a subtle one, add it to
`../showcase/README.md` (outside the repo) with a before-and-after image at
phone size. That folder is the source for posts about how the site evolves.

## Split view
`split.html` (generated by `build.py`) shows two recipes, each pane scrolling on
its own. It fetches the recipe pages and strips the footer, scripts and Recipe
Table view, so anything new added to recipe pages should be checked there too.

## Git: work in a cloud clone
Default for every session (owner's choice, 2026-11-26; replaces editing and
committing in the Mac clone): use the claude.ai GitHub connection.
1. Attach `rrranthony/ajyfood.com` with push access and clone it in the cloud.
2. Set the git identity (Anthony Young / rrranthony@users.noreply.github.com).
3. Edit, run `python3 build.py`, and show the change. After approval, commit and
   `git push origin HEAD:main`.
4. If the Mac is linked, `git pull --ff-only` in `Food Assistant/ajyfood.com`
   so it doesn't fall behind, first moving aside untracked drafts with the same
   names.

- The attach was once denied by the auto mode permission check and allowed after
  the owner asked for the GitHub connection by name. If denied, tell the owner.
- The Mac shell can't push (403 "Cowork blocked this request ... not git push").
  Last-resort fallback: the owner runs `scripts/push.sh` in their own Terminal.
- The Mac is still needed for `../project-tracker.md` and any drafts not yet
  pushed. Phone or Dispatch start with no connected folders: call
  `device_request_folder_access` for
  `/Users/anthony/Desktop/01 Projects/Food Assistant` (Mac awake, app running).
- Git in the Mac clone needs file-deletion permission on the folder, or it
  leaves lock files behind.
- Never print or Read `.secrets/github-token`. If `scripts/push.sh` reports
  `Invalid username or token`, the token expired; it needs Contents and Workflows
  read/write.

## Site and deploy notes
- Recipe pages have no file extension (`recipes/<slug>`). The deploy labels them
  `text/html` explicitly; `build.py --serve` does the same locally. Opening the
  files directly from disk won't render them.
- Local preview on the Mac needs the pinned markdown package first:
  `pip3 install -r requirements.txt`, then `python3 build.py --serve`.
- To remove a recipe, delete its markdown file; the next deploy removes the page.
  The sync's `--delete` is scoped to `recipes/` on purpose, so nothing else in
  the bucket can be deleted by a deploy.
- ajyfood.com is served by CloudFront in front of the S3 bucket, which is why a
  missing page returns 403 "Access Denied" (tracker thread 7). As of 2026-10-11
  CloudFront isn't caching pages, so deploys show immediately and the workflow
  has no cache-invalidation step. If stale pages appear after a deploy, add one.

## Working agreements
- Never commit or push without explicit approval — show a diff or summary first.
- Every recipe intake includes a "what changed" list (skipped items, substitutions, merged steps).
- Small, reviewable changes. Concise answers. Ask rather than guess.
