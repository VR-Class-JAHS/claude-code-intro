# Workshop: Building a tool-using agent in Unity

In 90 minutes, participants give a Claude-powered lab assistant a new tool and watch Claude decide when to use it, inside a VR physics lab.

## What you'll build

You'll add a `paint_object` tool to the lab assistant, so a request like "paint the heavy ball red" changes an object's color. You write one C# file of about 80 lines, many of them comments and color values. Claude decides when to call your tool and what to send it; you never write code that reads the request.

The lab already has ten tools (spawn objects, change gravity, measure, graph, and more). Yours works exactly like them: a C# class with a name, a description, an input schema and an `Execute` method.

**The tool-use loop** (one question, one or more rounds):

```text
You ask a question
  → ClaudeAgent sends the conversation + every tool's definition → proxy → Claude
  ← Claude answers with text (done), or with tool_use requests
       → Unity runs each requested tool's Execute
       → the results go back to Claude as tool_result blocks
       → repeat, up to 8 rounds
```

The proxy only passes messages through. Everything Claude knows about your tool comes from its name, description and schema.

| Part | Minutes | What you do |
| --- | --- | --- |
| Welcome | 0–10 | See the lab in the headset, then on your own screen |
| 1. Tour the lab | 10–25 | Ask questions in Play mode and watch Claude's tool calls |
| 2. How the loop works | 25–40 | Read the code that runs the loop, and one existing tool |
| 3. Write your own tool | 40–65 | Build `paint_object` |
| 4. Test it | 65–80 | Ask for it in plain words, then break its description on purpose |
| 5. Challenges and wrap-up | 80–90 | Extend it, and share what Claude did that surprised you |

Who it's for: people who have written some code, in any language. You don't need Unity or VR experience.

## Before you start

Your instructor runs the proxy, the small server that holds the Anthropic API key. You don't need a key of your own. Check these before the session:

- [ ] Unity Hub with **Unity 6000.3.28f1** installed (Android Build Support only if you'll build to a headset)
- [ ] A copy of the repo, opened in Unity Hub with **Add** → the `unity-project` folder inside it
- [ ] The project opens without red errors in the Console, and `Assets/Scenes/SampleScene` is open
- [ ] A code editor that knows C#: Visual Studio, Rider or VS Code with the C# extension
- [ ] Your laptop is on the same Wi-Fi as the instructor's computer
- [ ] The **proxy token** and **proxy address** from your instructor, in the form `http://<instructor's IP address>:8000`

Connect your copy to the proxy:

1. In Unity, choose **Claude Lab → Select Proxy Settings**. The first time, this creates a settings file for your computer.
2. In the Inspector, paste the token into **Proxy Token**.
3. Put the instructor's address in **Proxy Url**. On most networks the lab finds the proxy by itself, but the address is the fallback.

The settings file stays on your computer: git ignores it, so your token is never committed.

Change these settings outside Play mode: the lab reads them when Play starts. If Windows asks whether Unity may use networks, choose **Allow**, or the lab can't hear the proxy's announcements.

## Part 1: Tour the lab (15 min)

Goal: see Claude choose tools, and find where Unity logs each call.

1. Press **Play**. The Game view shows the lab through a simulated headset, with the assistant's panel on the left.
2. Open the Console (**Window → General → Console**) and dock it where you can see it.
3. Click the text box under the reply, type `Drop a ball from 2 meters.` and press Enter. The status line says *Claude used spawn object…*, then the reply appears and a ball waits in mid-air.
4. Press **Release** on the panel. The ball falls.
5. Read the Console. Each question leaves lines like these:

```text
[ClaudeAgent] You: Drop a ball from 2 meters.
[ClaudeAgent] Tool spawn_object {"type":"ball","height_m":2} -> ...
[ClaudeAgent] Claude: The ball is hanging at 2 m. Press Release when you're ready...
```

6. Ask `Make the ball twice as heavy and drop it from higher.` Count the tool calls in the Console. Claude usually reads the lab first (`get_scene_state`), then changes mass and height with `set_property`.
7. Ask `Paint the ball red.` No tool can do that yet. Note what Claude says: by the end of the session it will be able to.

**Check:** you can point to the Console line where Claude chose a tool, and the input it sent.

If the Console shows a line starting *[ProxyDiscovery] Found the lab computer at*, the lab found the proxy by itself. While the text box has focus, the lab pauses the keyboard controls so your typing doesn't move the simulated headset: click in the Game view outside the box before using them. Each question costs well under a cent, about $0.004 in our tests.

## Part 2: How the loop works (15 min)

Goal: know what happens between pressing Enter and seeing the reply. All of it is in three files under `Assets/ClaudeLab/Scripts`.

**`ClaudeAgent.cs`, method `RunTurn`.** Read it with this outline beside you:

1. Add the question to the conversation as a `user` message.
2. Send the whole conversation to the proxy, with the system prompt and the definition of every tool (`PostChat`). The proxy forwards it to Claude.
3. Add Claude's answer to the conversation. Show any text on the panel.
4. If `stop_reason` is not `tool_use`, Claude is done: stop.
5. Otherwise, run each tool Claude asked for (`RunTool`) and send the results back as a `user` message of `tool_result` blocks. Go to step 2.
6. Give up after `maxRounds` rounds (8 by default), so a confused turn can't run forever.

The key idea: **Unity never decides which tool to use.** It sends Claude the list of tools, runs whichever ones Claude asks for, and reports what happened. Claude does the choosing.

**`LabTool.cs`.** Every tool is a `MonoBehaviour` that fills in four things:

| Member | What it's for | Who reads it |
| --- | --- | --- |
| `ToolName` | The name Claude calls, like `set_gravity` | Claude, and `RunTool` to find the tool |
| `Description` | Plain words on what the tool does and when to use it | Claude, to decide whether to call it |
| `InputSchema` | JSON Schema for the input: names, types, allowed values | Claude, to build the input |
| `Execute(input)` | The C# that does the work and returns a short result | Unity runs it; Claude reads the result |

**`Tools/SetGravityTool.cs`.** A complete tool in under 70 lines. Notice three things you'll copy in Part 3:

- The description gives real numbers ("Earth 9.81, Moon 1.62") so Claude can map "the Moon" to a value.
- The schema's `enum` limits `place` to five words, so Claude can't invent a planet.
- Bad input returns `ToolResult.Error("...")` with a message that says what would work. Claude reads it and usually tries again correctly.

**Check:** in your own words, what does Unity send to Claude, and what does it send back after running a tool?

## Part 3: Write your own tool (25 min)

Goal: a `paint_object` tool that Claude can call. Leave Play mode first: code changes don't apply while it runs.

1. In the Project window, open `Assets/ClaudeLab/Scripts/Tools`. Right-click → **Create → Scripting → MonoBehaviour Script** and name it exactly `PaintObjectTool`. The file name and the class name must match.
2. Open it in your code editor and replace everything with the code below. The comments mark the four members from Part 2. Read sections 1 to 3 closely while your instructor walks through them: they are all Claude ever sees of your tool.
3. Save. Unity compiles when you switch back to it. Wait for the spinner in the bottom-right corner to stop, then check the Console has no red errors.
4. In the Hierarchy, select **Claude Lab Assistant**. In the Inspector, click **Add Component** and choose **Paint Object Tool**. When Play mode starts, `ClaudeAgent` collects every tool on this object, so there's no list to update.
5. Save the scene (**Ctrl+S**) so the tool stays on the assistant.

```csharp
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace ClaudeLab
{
    /// <summary>
    /// paint_object: changes the color of objects already in the lab, so students can tell them apart.
    /// </summary>
    public class PaintObjectTool : LabTool
    {
        [Tooltip("The spawner whose objects get painted. Defaults to one on this GameObject or its children.")]
        public SpawnObjectTool spawner;

        // 1. The name Claude calls.
        public override string ToolName => "paint_object";

        // 2. What Claude reads to decide when to use it.
        public override string Description =>
            "Change the color of objects already in the lab, so students can tell them apart. " +
            "name: an object like 'ball #1', or a type like 'ball' to paint every ball. " +
            "Use get_scene_state first if you don't know the names.";

        // 3. The input Claude must send, as JSON Schema.
        public override JObject InputSchema => JObject.Parse(@"{
            ""type"": ""object"",
            ""properties"": {
                ""name"":  { ""type"": ""string"", ""description"": ""An object like 'ball #1', or a type like 'ball'."" },
                ""color"": { ""type"": ""string"", ""enum"": [""red"", ""orange"", ""yellow"", ""green"", ""blue"", ""purple"", ""white"", ""black""] }
            },
            ""required"": [""name"", ""color""]
        }");

        void Awake()
        {
            if (spawner == null) spawner = GetComponentInChildren<SpawnObjectTool>();
        }

        // 4. What happens when Claude calls it. The returned text goes back to Claude.
        public override ToolResult Execute(JObject input)
        {
            string name = (string)input["name"];
            string colorName = ((string)input["color"])?.ToLowerInvariant();

            Color color;
            switch (colorName)
            {
                case "red": color = new Color(0.9f, 0.2f, 0.2f); break;
                case "orange": color = new Color(0.95f, 0.55f, 0.15f); break;
                case "yellow": color = new Color(0.95f, 0.85f, 0.2f); break;
                case "green": color = new Color(0.25f, 0.75f, 0.3f); break;
                case "blue": color = new Color(0.25f, 0.45f, 0.95f); break;
                case "purple": color = new Color(0.6f, 0.3f, 0.85f); break;
                case "white": color = Color.white; break;
                case "black": color = new Color(0.1f, 0.1f, 0.1f); break;
                default:
                    return ToolResult.Error($"Unknown color '{colorName}'. Use red, orange, yellow, green, blue, purple, white or black.");
            }

            var targets = LabQuery.Find(spawner, name);
            if (targets.Count == 0) return ToolResult.Error(LabQuery.NotFound(spawner, name));

            foreach (var t in targets)
            {
                // A pendulum is painted on its bob; balls, blocks and ramps on themselves.
                // MeshRenderer, not Renderer: the bob also has a LineRenderer for its string.
                Rigidbody body = LabQuery.MovingBody(t);
                var renderer = (body != null ? body.transform : t).GetComponent<MeshRenderer>();
                if (renderer != null) renderer.material.color = color;
            }

            return ToolResult.Ok($"Painted {string.Join(", ", targets.Select(t => t.name))} {colorName}.");
        }
    }
}
```

What each part does:

- **Description.** Written for Claude, not for a person reading the code. It says what the tool is for, how to name objects, and which tool to call first if Claude doesn't know the names.
- **Schema.** The `enum` keeps Claude to eight colors you've defined. `required` means Claude must always send both fields.
- **`LabQuery.Find`.** A helper the lab's tools share. It accepts `ball #1` or just `ball`, and its "not found" message lists what is in the lab, so Claude can correct itself.
- **The result.** One short sentence of what actually changed. Claude turns it into the reply the student sees.

**Check:** the Inspector shows **Paint Object Tool** on Claude Lab Assistant, and the Console has no errors.

Stuck? The finished file is `workshop/PaintObjectTool.cs` at the top of the repo. Copy it into `Assets/ClaudeLab/Scripts/Tools` in place of yours.

## Part 4: Test it (15 min)

Goal: see Claude use your tool from plain words, then see how much the description matters.

**Use it.** Press Play and try these, watching the Console after each:

1. `Drop a ball and a block, then paint the ball red.` Look for a `paint_object` line and the input Claude chose for it.
2. `Paint everything green.` Balls start orange and blocks blue. Did Claude paint each object, or call your tool once with a type?
3. `Make the block pink.` Pink isn't in your list. Does Claude pick a color that is, or tell the student it can't?
4. Ask `Paint the ball red.` again, the question from Part 1 that Claude couldn't do.

**Break it on purpose.** Leave Play mode and make the description useless:

```csharp
public override string Description => "Does a thing.";
```

Save, wait for Unity to compile, press Play and ask `Paint the ball green.` Claude will probably still use it: the name `paint_object`, the list of color names and the `name` field's description all still say what it does. Remove those clues one at a time (rename the tool to `tool_7`, delete the field descriptions, then the `enum`) and ask again after each. Then put everything back.

Write down what changed. This is the main lesson of the session: **the name, description and schema are the whole interface.** Claude never sees your `Execute` code, only what you tell it.

**Optional: in the headset.** If your instructor has a Quest set up, your tool also works in a headset build. The build doesn't need any code changes; ask your instructor before building, since it takes several minutes.

## Part 5: Challenges and wrap-up (10 min)

There's time for the first challenge in class; the others are for afterwards. They get harder down the list.

1. **Change the system prompt, not the code.** In **Claude Lab → Select Proxy Settings**, the **System Prompt Override** field replaces the lab's built-in instructions on your computer, so start from those: copy the text of `DefaultSystemPrompt` from `Assets/ClaudeLab/Scripts/ClaudeProxySettings.cs` into the field (the words inside the quotes, without the quotes and `+` signs). Then add a sentence such as "Before a student presses Release, ask them to predict what will happen." Ask for an experiment and compare the replies. Clear the field afterwards to go back to the built-in instructions. If you have time, try the field with only your new sentence: Claude loses the lab's instructions, including how to read the lab snapshot, and you can see what changes.
2. **Any color.** Let Claude send a hex color like `#ff8800`: drop the `enum`, describe the format in the schema, and parse it with `ColorUtility.TryParseHtmlString`. Then ask for "sky blue". Which works better for students, a fixed list or free colors?
3. **Make it permanent.** Add `typeof(PaintObjectTool)` to the `ToolTypes` list in `Assets/ClaudeLab/Editor/ClaudeLabSetup.cs`. To see it work, open a new scene (**File → New Scene**), run **Claude Lab → Add Lab Assistant to Scene**, and check that Paint Object Tool is on the new assistant. In SampleScene nothing happens, because the tool is already there.
4. **A physics tool: air resistance.** Write `set_air_resistance`, which sets a ball or block's `Rigidbody.linearDamping`. Drop two balls, one with air resistance, and graph their speed. Watch the description: `set_property` already changes other properties, so yours must make clear when Claude should pick it.

**Wrap-up.** Share one thing Claude did that you didn't expect: a tool it chose, an input it invented, or how it recovered from an error.

## If something goes wrong

The messages in quotes are what the panel or the Console actually shows.

| What you see | Why | Fix |
| --- | --- | --- |
| "No proxy settings or token on this computer" | No settings file yet, or an empty token | **Claude Lab → Select Proxy Settings**, then paste the token |
| "Proxy rejected the token" | The token doesn't match the proxy's | Copy it again from your instructor; check for a missing character or a trailing space |
| "Request to http://localhost:8000/chat failed" | The lab didn't find the proxy on the network, so it used the default address. A wrong token causes this too: the lab ignores the proxy's announcements unless the token matches | Check the token, set **Proxy Url** to the instructor's address, check you're on the same Wi-Fi, then press Play again |
| "Claude is busy with the class's questions" | The whole class hit the API's rate limit at once | Wait a few seconds and ask again |
| **Paint Object Tool** isn't in the Add Component list | The script didn't compile, or the file name and class name differ | Fix the red errors in the Console; rename the file to `PaintObjectTool.cs` |
| Claude says it can't change colors | The tool isn't on Claude Lab Assistant, or was added during Play mode | Leave Play mode, check the Inspector, press Play again |
| "Stopped after 8 rounds without a final answer" | Claude kept calling tools without finishing, often retrying a tool that keeps failing | Read the tool results in the Console; make your error messages say what would work |
| Panel buttons don't respond after typing | Seen once while building the lab and not reproduced. The text box keeping focus is a guess | Click in the Game view outside the text box. If that doesn't help, stop Play mode and start it again |
| Objects are bright purple in a headset build | Spawned objects have no material that the build includes | Run **Claude Lab → Add Lab Assistant to Scene** once; it fixes the material |
