---
name: license-tier
description: Set, change or remove the license tier of a dashboard tile in ssplbilling and the license generator repo (/home/erpdev/license_gen). Use when adding a tile to a tier (Ultra Lite / Lite / Standard / Enterprise), moving a tile between tiers, making a tile Free (never gated), making it ride on another feature, or when a licensed customer cannot open a page. Called by the new-page skill.
---

# License Tier for a Tile

A tile id that is in no tier is unlocked only by a `["*"]` license, so customers with a tier license can never open it.
The tier must be set in **two repos**: this app, and `/home/erpdev/license_gen`.

## 0. Ask first

If the user has not said, use `AskUserQuestion` to ask what the tile should be:
- **Tier**: `Ultra Lite` / `Lite` / `Standard` / `Enterprise`.
- **Free**: never license gated.
- **Rides on**: unlocked with a parent feature (e.g. `mobile-bill` rides on `sales`). It still needs a tier.

Never guess. The tier decides who can see and buy the page.

Tiers are cumulative and cheapest first: `ultra-lite` → `lite` → `standard` → `enterprise`. Tier ids are lowercase and hyphenated; the license token is `tier:<id>`.

Before editing, find where the tile is now:

```bash
grep -n "'<tile-id>'\|\"<tile-id>\"" ssplbilling/api/license_api.py frontend/src/composables/usePermission.js license_features.json
grep -n "\"<tile-id>\"" /home/erpdev/license_gen/generate_license.py /home/erpdev/license_gen/web/app.js
```

## 1. App: `ssplbilling/api/license_api.py`

- **Tier**: add the tile id to that tier's list in `LICENSE_TIERS`. When moving, remove it from the old tier. A tile may be in only one tier (`test_no_tile_in_two_tiers`).
- **Free**: remove it from every tier, and add it to the `# Free tiles (...)` comment near the top. Free tiles are listed in three places that must agree: this comment, `LICENSE_FREE_TILES` (step 2) and `FREE_TILES` in the test (step 4).
- **Rides on**: add it to the parent's list in `LICENSE_FEATURE_CHILDREN` **and** still list it in a tier in `LICENSE_TIERS`, because tiers skip the children map. Usually it goes in the parent's tier.

`get_tile_tier()` reads `LICENSE_TIERS`. `sync_dashboard_tiles()` in `ssplbilling/setup.py` copies it into `license_tier` on the **SSPL Dashboard Tile** record on every `bench migrate`.

## 2. App: `frontend/src/composables/usePermission.js`

- **Free** only: add the id to `LICENSE_FREE_TILES`. When moving a Free tile into a tier, remove it from there.
- Tier changes need nothing here.

## 3. App: `license_features.json` (repo root)

Keep this in step with `license_api.py`:
- `license_tiers[]` with the matching `id`: its `tiles` list (remove from the old tier when moving).
- `feature_children`: mirror `LICENSE_FEATURE_CHILDREN`.
- `features`: sorted list of all gated ids. Add for a new tile; remove when it becomes Free.
- `features_by_category["Add-ons from <Tier Label>"]`: entry `{ "id": "<tile-id>", "name": "<Label>" }`. Move it to the new tier's category when changing tier; drop it for Free.
- `pages` / `pages_by_feature`: only for a new page. Copy the shape of an existing entry.
- Counts: recompute `page_count`, `feature_count`, `category_count`.

Check it still parses:

```bash
python3 -c "import json; json.load(open('license_features.json'))"
```

## 4. App: test

Add a case to `ssplbilling/api/test_license_api.py`, modelled on `test_order_reminder_is_enterprise`: assert `get_tile_tier("<tile-id>")` gives `("<tier-id>", "<Tier Label>")`, and that `expand_license_features(["tier:<tier-id>"])` grants it while the tier below does not.

**Free**: also add the id to the `FREE_TILES` set at the top of the test file (remove it when the tile moves into a tier). Otherwise `test_every_dashboard_tile_has_a_tier` fails. Run:

```bash
bench --site <site> run-tests --app ssplbilling --module ssplbilling.api.test_license_api
```

`test_every_dashboard_tile_has_a_tier` fails if a non-Free tile in `DASHBOARD_TILES` has no tier.

## 5. License generator repo: `/home/erpdev/license_gen`

Skip this step for Free tiles, except to remove an id the tile had before.

It is a separate git repo. Follow the same workflow there: checkpoint commit first, commit after. **Never push unless the user asks.**

- `generate_license.py`: add the id to `ALL_FEATURES` and keep it sorted.
- `web/app.js`:
  - `DEFAULT_CATEGORIES["Add-ons from <Tier Label>"]`: add `{ id: "<tile-id>", label: "<Label>" }`. Note the key here is `label`, while `license_features.json` uses `name`.
  - `TIER_OWN_TILES["tier:<tier-id>"]`: add the id. When moving, remove it from the old tier in both tables.
- `web/sample_features.json`: copy `features_by_category` from the app's `license_features.json`.
- `web/sw.js`: bump the cache version, `const CACHE = "ssplbilling-license-gen-vN"` to `vN+1`. Otherwise browsers keep the old UI.

Verify:

```bash
cd /home/erpdev/license_gen
./venv/bin/python generate_license.py --site test.local --tier <tier-id> --key-file private_key.b64 --output /tmp/x.json
node --check web/app.js
```

**Never print or read out `private_key.b64`.**

## 6. Apply

```bash
bench --site <site> migrate     # syncs license_tier onto the SSPL Dashboard Tile
cd frontend && yarn build       # only if usePermission.js changed
```

Check the tile:

```bash
bench --site <site> execute frappe.client.get_value \
  --kwargs "{'doctype':'SSPL Dashboard Tile','filters':{'name':'<tile-id>'},'fieldname':'license_tier'}"
```

## Notes

- Changing a tier changes access for licenses already issued: a tile moved to a higher tier disappears for customers on the lower one. Say so in the response.
- Ids are exact, case-sensitive tile ids (e.g. `Cashier-Management`). Tiers never alias ids.
