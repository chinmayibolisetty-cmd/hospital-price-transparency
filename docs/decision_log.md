# Decision log

One line per work session.

| Date | Task | Claude Code suggested | What I chose and why |
| --- | --- | --- | --- |
| 2026-12-15 | Project setup | Repo structure, CLAUDE.md, .gitignore | Kept the Python environment outside the iCloud-synced Desktop to save storage and sync time |
| 2026-12-16 | dbt staging models | Drop files not dated 2026; 50× flag against the overall service median; flag unknown billing class | Flag stale files instead of dropping (kept Cedars-Sinai); 50× rule by service and setting; unknown billing class kept, tested as a sensitivity check |
