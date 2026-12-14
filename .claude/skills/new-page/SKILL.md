---
name: new-page
description: Add a new page (route + dashboard tile + permissions + license tier) to the ssplbilling Vue SPA. Use whenever creating a new page, screen, module or tile in frontend/src/pages, or adding a sub-page under an existing tile.
---

# Adding a New Page

> **MANDATORY — a new page is not done until its tile is registered in the dashboard tile access list.**
> Skipping the tile registration means the page exists but no non-admin user can ever be granted it.
> **MANDATORY — it is also not done until its license tier is set here AND in `/home/erpdev/license_gen`.**
> A tile id in no tier is unlocked only by a `["*"]` license, so tier-licensed customers can never open it.

0. **Ask first, before writing code** — use `AskUserQuestion` to ask the user:
   - **Bucket** — `Sales` / `Purchase` / `Stock` / `Accounts` / `Ledger View` / `SSPL Special` / `Report`.
   - **License tier** — `Ultra Lite` / `Lite` / `Standard` / `Enterprise`, or **Free** (never license gated), or **Rides on** an existing feature (e.g. Mobile Bill rides on `sales`).

   Never guess either; both decide who can see and buy the page.

1. **Page** — create `frontend/src/pages/<Name>.vue`.
2. **Route** — `frontend/src/router.js`: add the import and a route entry with a unique `name`.
3. **Tile master (the tile access list)** — add a `("<tile-id>", "<Label>", "<Bucket>")` tuple to `DASHBOARD_TILES` in `ssplbilling/setup.py`. `sync_dashboard_tiles()` upserts the **SSPL Dashboard Tile** records on every `bench migrate` (via the `after_migrate` hook); those records are exactly what the **SSPL Dashboard Tile Access** doctype offers for selection. Existing buckets: `Sales`, `Purchase`, `Stock`, `Accounts`, `Ledger View`, `SSPL Special`, `Report`.
4. **Dashboard tile** — add `{ id, bucket, name, desc, icon, shortcut }` to the `allTiles` array in `frontend/src/pages/Dashboard.vue`. Bucket keys there are lowercase: `sales | purchase | stock | accounts | ledger | sspl | report`.
5. **Tile navigation** — `openModule()` in `Dashboard.vue` pushes `/<tile-id>`. If the route path differs from the tile id, add `'<tile-id>': '/actual/path'` to `routeAliases`. Either way add the tile id to `readyModules`, or clicking the tile alerts "Coming soon".
6. **Route permission** — `frontend/src/composables/usePermission.js`: add `'<tile-id>': '<RouteName>'` to `TILE_ROUTE_MAP`, and add `<RouteName>` to the relevant role set (`BILLER_ROUTES` / `CASHIER_EXTRA_ROUTES` / `ACCOUNTS_ROUTES`), which is the fallback used when no tile access record is configured.
7. **License tier**: follow the `license-tier` skill (`.claude/skills/license-tier/SKILL.md`) with the answer from step 0. It covers `LICENSE_TIERS` / `LICENSE_FEATURE_CHILDREN` / `LICENSE_FREE_TILES`, `license_features.json` (including the new `pages` / `pages_by_feature` entry), the test, and the license generator repo `/home/erpdev/license_gen`.
8. *(Covered by step 7: license generator repo.)*
9. **Apply** — `bench --site <site> migrate` (syncs the tile + tier), then `yarn build` in `frontend/`.

Verify the tile landed:

```bash
bench --site <site> execute frappe.client.get_value \
  --kwargs "{'doctype':'SSPL Dashboard Tile','filters':{'name':'<tile-id>'},'fieldname':'tile_label'}"
```

**Sub-pages that have no tile of their own** (e.g. `/hrms/employees`, `/hrms/essl-machines`): skip steps 0 and 3–5, 7–8, and do **not** add them to `TILE_ROUTE_MAP` — that map is reverse-searched by the license `features` gate, so a route mapped to a tile id absent from the license is blocked outright. Grant them explicitly inside the tile-override block of `canAccessRoute` instead, keyed on the parent tile:

```js
if (tileIds.includes('hrms')) allowed.add('EsslMachines')
```

