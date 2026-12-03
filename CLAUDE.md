# VR Physics Lab: notes for Claude Code

A Unity VR physics lab (Meta Quest 3/3S) where a Claude-powered assistant sets up experiments through tool use. Built as a learning project that will become a teachable workshop.

## Read first
- `PROGRESS.md`: what works, what's tested, how to start a session, next steps. Start with its "Next session" section.
- `PRIVATE.md` (private repo only): links to the project plan and student trial kit, the names of the school's network and servers, and how to publish to the public repo.
- Dev log: one entry per working session: what was built, where Claude Code helped, where the developer stepped in, and what broke. Add an entry as work lands. In the public repo it's `DEVLOG.md`; in the private repo it's the project plan (see `PRIVATE.md`).
- `workshop/`: the workshop's lab guide, instructor notes and answer file. These markdown files are the only copy: keep the guide in step with the code when tools or settings change.

## Layout
- `unity-mcp/`: MCP server that lets Claude Code drive the open Unity Editor through `Assets/ClaudeLab/Editor/ClaudeLabBridge.cs` (see its README).
- `vr-lab-proxy/`: FastAPI proxy that holds the Anthropic API key (`main.py`) and announces itself on the Wi-Fi (`discovery.py`).
- `unity-project/`: the Unity project (Unity 6000.3.28f1, URP, XR Interaction Toolkit 3.5, OpenXR for Android/Quest).
  - `Assets/ClaudeLab/Scripts/`: `ClaudeAgent` (tool loop), `ClaudeLabPanel` (in-headset UI) and helpers.
  - `Assets/ClaudeLab/Scripts/Tools/`: one `LabTool` subclass per tool. New tools also go in `ToolTypes` in `Editor/ClaudeLabSetup.cs`.
  - `Assets/ClaudeLab/Editor/`: the **Claude Lab** menu (add assistant, add panel, proxy settings, build the lab room).
  - `SampleScene` holds only the lab: the XR rig, Lighting, EventSystem, the Claude Lab Assistant and panel, and the *Lab Room* (8.5 × 6 m, built by **Claude Lab → Build Lab Room**, lined up with the spawn area). The VR template's demo objects, UI, room and teleport setup were removed on 2026-11-20.
- `workshop/`: `lab-guide.md`, `instructor-notes.md`, and the finished `PaintObjectTool.cs`. The tool stays outside `unity-project/` so Unity doesn't compile it next to a participant's own copy.

## How we work
- One branch and pull request per piece of work; the user merges. Commit or push only when asked.
- Create branches with `--no-track` (e.g. `git switch -c <name> --no-track origin/main`) so they have no upstream and GitHub Desktop offers to publish them as new branches.
- The user tests every change in Play mode (XR Interaction Simulator) and on the Quest before merging. Say plainly what has and hasn't been tested.
- When the `unity-vr-lab` MCP tools are available and Unity is open, use them to check your own changes first: `unity_status` and `console_logs` after edits (compile errors), and in Play mode `lab_ask` / `lab_release` / `lab_status` for end-to-end checks. `lab_ask` spends API credit. The user's Play-mode and Quest tests still decide what's tested.
- After changing anything in `vr-lab-proxy/`, run its offline tests (`.venv\Scripts\python -m unittest discover -s tests -v`, free) and add tests for new behavior. `tests\live_check.py` checks a running proxy; its `--spend` option uses API credit. See the proxy README's *Tests* section.
- Check what a PR actually contains before calling work merged (one commit once landed after its PR was merged).
- Unity rewrites scene and settings files. Before committing, look at what changed and leave out unrelated churn: `ProjectSettings/ProjectSettings.asset` and `UnityConnectSettings.asset` changes that clear the Unity Cloud link, line-ending-only changes, the TextMesh Pro fallback font asset, an empty `Assets/Resources` folder.
- Editing `SampleScene.unity` on disk while Unity has it open: tell the user to choose Reload, and not to save before reloading.
- If Play mode starts with a flood of `NullReferenceException`s from the XR template's UI (`LazyFollow`, the affordance system) and lab requests fail with `Request to /chat failed` (a blank proxy address), that Play session started broken, seen twice when Play was pressed straight after a recompile. Exit Play mode and enter it again once Unity has settled; it has come up clean each time.
- After Play mode the scene sometimes shows unsaved changes nobody made (*Driving RectTransform*, Unity's UI layout). **Don't Save** is safe; the `play_mode` tool won't enter Play mode until they're cleared.
- On the school computer, git isn't on the command line and only GitHub Desktop is signed in to GitHub: use GitHub Desktop's git, and let the user publish branches and open PRs there.
- At school, Claude Code only reaches Anthropic while the NetBird exit node is on, or on the user's phone hotspot. Never ask the user to turn it off or switch networks mid-session to test something: the session loses its connection. To test another network, leave a script running that waits for the switch and records results to a file, then read it once the user is back (see *Classroom network* in `PROGRESS.md`).
- This repo has a public copy, github.com/JessieRoeder/vr-physics-lab, published with `tools/public-sync/publish-public.ps1` (private repo only). Write every file so it could be published: no IP addresses, headset serial numbers, server, router or Wi-Fi names, people's names, school details, Unity Cloud IDs or claude.ai links. Those go only in `PRIVATE.md` and `PROGRESS.md`, which are never published. The script's deny list blocks most slips; see `tools/public-sync/README.md`.
- Memory saved by Claude Code stays on the computer it was saved on. Anything a session on another computer needs goes in this file, `PROGRESS.md` or the project plan.

## Never commit
- `vr-lab-proxy/.env` (API key and proxy token; the file must be named `.env` with the dot).
- `Assets/ClaudeLab/Settings/Resources/ClaudeProxySettings.asset` (holds the token; gitignored). Each computer has its own; code loads it by name, so scenes never link to it.
- Builds (`*.apk`), `*_BurstDebugInformation_DoNotShip/` and `*_BackUpThisFolder_ButDontShipItWithYourGame/` (all gitignored).
- Settings files a build rewrites without a real change: the URP configs (line endings), `SampleScene.scenetemplate`, `OpenXRPackageSettings.asset` (it holds two copies of some Android XR features, and builds swap which one the list points to; keep *Android XR Support* off for Quest), and *Preloaded Assets* in `ProjectSettings.asset` (XR settings that builds add and remove).
