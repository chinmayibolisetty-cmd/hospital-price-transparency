# Decision log

One line per work session.

| Date | Task | Claude Code suggested | What I chose and why |
| --- | --- | --- | --- |
| 2026-12-15 | Project setup | Repo structure, CLAUDE.md, .gitignore | Kept the Python environment outside the iCloud-synced Desktop to save storage and sync time |
| 2026-12-16 | dbt staging models | Drop files not dated 2026; 50× flag against the overall service median; flag unknown billing class | Flag stale files instead of dropping (kept Cedars-Sinai); 50× rule by service and setting; unknown billing class kept, tested as a sensitivity check |
| 2026-12-16 | Service summary and billing notes | Flag professional fee revenue codes (0960–0989) and leave them out of comparable rates, after finding knee arthroscopy and imaging component charges | Summary uses one median per hospital, with 10th/90th percentiles; 59400, 59510 and 99204 marked "may include professional fees" and left out of the quality model; MS-DRG 807 and 788 added to the next Colab run |
| 2026-12-16 | CMS crosswalk | Locations CCN first; flagged 3 wrong license matches; proposed pooling price lists at the CCN | Crosswalk CCN wins when the locations CCN is not in CMS, not a hospital range, or a parent's; 3 fixes by name and address plus 2 more found by address audit (UCLA West Valley, Mercy Bakersfield); analysis grain is the CCN with n_price_lists; coverage gaps documented |
