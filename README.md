# VR Physics Lab with a Claude lab assistant

A virtual-reality physics lab for the Meta Quest 3/3S in which students ask a Claude-powered lab assistant to set up experiments, out loud or with preset buttons, and the assistant builds them by calling tools. "Drop a ball and a block from 3 meters on the Moon and graph their energy" can turn into a chain of tool calls: it checks what's already in the lab, sets the gravity, spawns the objects, starts a measurement, and asks the student to predict what will happen before they press **Release**.

It was built in about two weeks with Claude Code for a school VR class, and tried with students and teachers. [DEVLOG.md](DEVLOG.md) records every session: what was built, where Claude Code helped, where a person had to step in, and what broke.

## How it works

```
Quest headset (Unity app)                     Proxy computer                      Anthropic
┌───────────────────────────┐   Wi-Fi   ┌──────────────────────────┐  HTTPS  ┌────────────┐
│ panel: presets, voice,    │──────────▶│ vr-lab-proxy (FastAPI)   │────────▶│ Claude API │
│ reply, graph, Release     │◀──────────│ holds the API key        │◀────────│            │
│ ClaudeAgent: tool loop    │           │ Whisper speech-to-text   │         └────────────┘
│ LabTool handlers (C#)     │           │ prompt caching, retries  │
└───────────────────────────┘           └──────────────────────────┘
```

- **The headset runs the agent loop.** `ClaudeAgent` sends the conversation and the tool definitions to the proxy. When Claude answers with `tool_use`, Unity runs the matching C# handler and sends back a `tool_result`, repeating (up to 8 rounds) until Claude answers in plain text.
- **The proxy holds the API key**, so no key ships inside the app. Headsets find it on the Wi-Fi by themselves through a signed UDP announcement. It also runs Whisper locally, so students' voices never leave the classroom; only the transcribed text goes to Claude.
- **Each question carries a snapshot of the lab** (every object, where it is, whether it has fallen), because students press Release, grab and throw things without Claude being told.
- **Classroom network:** the school network blocks the Claude API, so the proxy computer routes API traffic through a locked-down cloud exit node. Headsets only ever talk to the proxy. See [vr-lab-proxy/README.md](vr-lab-proxy/README.md).

## The tools Claude can call

| Tool | What it does |
|---|---|
| `get_scene_state` | Lists every object (type, mass, height, position, speed, waiting or falling, friction, bounciness), plus gravity and the timer |
| `spawn_object` | Creates a ball, block, pendulum or ramp; balls and blocks wait in mid-air for Release, and can be placed at the top of a ramp |
| `set_property` | Changes an object's mass, height, velocity, friction or bounciness |
| `set_gravity` | Earth, Moon, Mars, Jupiter, zero, or a number |
| `release_objects` | Drops everything that's waiting (the panel's Release button does the same without Claude) |
| `measure_object` | Height, speed, mass, and each drop's fall time and impact speed |
| `lab_timer` | A stopwatch on the panel |
| `start_measurement` / `read_measurement` | Records height, speed, velocity or energy as a live graph, then gives Claude the numbers to explain it |
| `clear_lab` | Removes everything spawned |

Each tool is one small C# class in `unity-project/Assets/ClaudeLab/Scripts/Tools/`: a name, a description Claude reads to decide when to use it, a JSON input schema, and a handler. When a handler fails, it returns the error to Claude as a `tool_result` instead of throwing, and Claude recovers.

## What's in this repo

| Folder | What it is |
|---|---|
| `unity-project/` | The Unity 6 project (URP, XR Interaction Toolkit, OpenXR for Quest). The lab code is all in `Assets/ClaudeLab/`. |
| `vr-lab-proxy/` | The FastAPI proxy: `/chat`, `/transcribe`, discovery broadcasts, an optional question log, and the exit-node setup. |
| `unity-mcp/` | An MCP server that lets Claude Code drive the open Unity Editor: inspect the scene, enter Play mode, read the Console, and ask the lab a question the way a student would. It's how Claude Code tested its own changes. |
| `workshop/` | A 90-minute workshop, "Building a tool-using agent in Unity", in which participants add a `paint_object` tool: the lab guide, instructor notes and answer file. |
| `tools/` | Classroom helpers: a USB installer for a cart of headsets, and a script that moves Windows laptops onto one Wi-Fi network. |
| `CLAUDE.md`, `PROGRESS.md` | The working notes Claude Code read at the start of every session: how the project is run, and where things stood. |
| `DEVLOG.md` | The session-by-session development log. |

## Running it

You need Windows, Python 3.12 or 3.13, Unity 6000.3.28f1 with Android Build Support, an Anthropic API key, and (for the headset) a Meta Quest 3 or 3S in developer mode.

1. **Proxy:** in `vr-lab-proxy/`, create a virtual environment, `pip install -r requirements.txt`, copy `.env.example` to `.env`, and fill in `ANTHROPIC_API_KEY` and a long random `PROXY_TOKEN`. Start it with `python -m uvicorn main:app --host 0.0.0.0 --port 8000`, and allow port 8000 through the Windows firewall (the command is in [vr-lab-proxy/README.md](vr-lab-proxy/README.md)).
2. **Unity:** open `unity-project/` in Unity Hub and open `Assets/Scenes/SampleScene`. Run **Claude Lab → Select Proxy Settings**, which creates the local settings asset and copies the token from `.env`. Press Play: the XR Interaction Simulator lets you click the panel's buttons in the Editor.
3. **Headset:** switch the platform to Android, set Run Device to the Quest, and **Build And Run**. With the headset on the same Wi-Fi as the proxy, it finds the proxy by itself.

`PROGRESS.md` has more detail, including what isn't in git and how to recreate it on a new computer.

## Status

Working and tested in the Unity Editor and on Quest 3S headsets, including a first student try-out and a demo for teachers. The workshop is drafted but hasn't had a dry run. Ideas for next steps are at the end of `PROGRESS.md`.

## License

The project's own code and docs are under the [MIT License](LICENSE). Unity's VR template content, the XR Interaction Toolkit samples, TextMesh Pro and its fonts, and other packages in `unity-project/` keep their own licenses.
