# Keeping the public repo in step

The public repo (github.com/JessieRoeder/vr-physics-lab) is a filtered copy of this one. Shared files are written so they could be public (see the rule in `CLAUDE.md`), so most of syncing is copying. This folder is never published.

| File | What it's for |
|---|---|
| `publish-public.ps1` | Builds the public copy, scans it, and makes a branch in the public repo |
| `private-only.txt` | Paths never published: `PRIVATE.md`, `PROGRESS.md`, this folder |
| `public-only.txt` | Paths the public repo keeps as its own: its `PROGRESS.md` and `DEVLOG.md` |
| `deny-list.txt` | Patterns that must never appear in public: private IP ranges, server and network names, headset serials, key and ID formats, the school's name and domain, claude.ai links |

## Private → public (the usual direction)

1. Merge the work here as usual, and pull `main` in GitHub Desktop.
2. From the repo folder, check what would change:
   ```powershell
   tools\public-sync\publish-public.ps1 -DryRun
   ```
   The first run clones the public repo next to this one, into `..\vr-physics-lab`.
3. If the list looks right, run it for real, with a message for the public commit:
   ```powershell
   tools\public-sync\publish-public.ps1 -Message "Add the proxy tests"
   ```
   It makes a branch named `sync-<date>` in the public repo.
4. In GitHub Desktop, open the public repo (the first time: **File → Add local repository** → `vr-physics-lab`), switch to the `sync-…` branch, review the changes, **Publish branch**, **Create Pull Request**, and merge it.
5. If new sessions were added to the project plan's dev log, update the public `DEVLOG.md` in that same branch: it's public-only, so publishing never touches it. The same goes for the public `PROGRESS.md`.

What the script does and doesn't do:
- It uses committed files only (`main` by default), never your working folder, so Unity's unsaved churn and local files can't leak.
- The public repo gets one new commit on top of its own `main`; the private repo's history never goes there.
- It clears the Unity Cloud IDs in `ProjectSettings.asset` and refuses to publish `.env`, `ClaudeProxySettings.asset`, `.apk` files or question logs.
- If any line matches the deny list, it stops, lists the lines, and makes nothing. Reword the line here (or move the detail to `PRIVATE.md`), commit, and run it again. If a match is a false alarm, narrow its pattern in `deny-list.txt`.
- The scan can't recognize every private detail. A new name it doesn't know about gets through, so read the PR's changes before merging, and add new private names to `deny-list.txt` as they come up.

## Public → private (when a fix starts in the public repo)

Because the shared files are identical, a public commit applies here cleanly. From this repo's folder, on a new branch:

```powershell
git switch -c <branch-name> --no-track origin/main
git fetch ..\vr-physics-lab main
git log --oneline FETCH_HEAD -5                       # find the commit
git cherry-pick <commit>
```

Then open a PR here as usual. If the commit also changed the public `PROGRESS.md` or `DEVLOG.md`, drop those parts (`git checkout HEAD~1 -- PROGRESS.md`, then `git commit --amend`): those files are separate in each repo. On the school computer, use GitHub Desktop's copy of git in place of `git` (see the git note in `CLAUDE.md`).
