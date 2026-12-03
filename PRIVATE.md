# Private details

This file and `PROGRESS.md` are the only places for details that must stay out of the public repo (github.com/JessieRoeder/vr-physics-lab). `tools/public-sync/publish-public.ps1` never publishes them. Everything else in this repo is written so it could be public: see the rule in `CLAUDE.md`.

## Docs outside the repo
- **Project plan** (Week 1 checklist, tool table, dev log): https://claude.ai/artifact/Gix4UhJHzP5EFNaNtT9B8z. A Claude Docs doc: read and edit it with the Claude Docs tools. Keep its checklist and dev log current as work lands. The public repo's `DEVLOG.md` is a cleaned-up copy of the dev log; update it when publishing if new sessions were added.
- **Student trial kit** (observation sheet to print, school computer checklist): https://claude.ai/artifact/9KMFPMNATPA6Hqst1AW1yB
- **Old workshop doc**: https://claude.ai/artifact/3yMhS3p7HKiRJsqyRnUNCm. No longer updated: the lab guide and instructor notes now live only in `workshop/`.

## Names that stay private
Shared files use generic words; these are the real ones.

| In shared files | Here |
|---|---|
| the cloud exit node, `exit-node` in example commands | the DigitalOcean droplet `vr-lab-exit` (manage it with `ssh root@vr-lab-exit`) |
| the classroom network | the Meta router `NETGEAR_11ac` |
| the school Wi-Fi | `ncpsp` |
| the demo laptop | `27Q480-PW0GHL1B` |

## Publishing to the public repo
See `tools/public-sync/README.md`. In short: commit and merge here first, run `tools\public-sync\publish-public.ps1`, then publish the branch it makes in the public repo from GitHub Desktop and merge its PR.
