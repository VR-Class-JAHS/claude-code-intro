# Instructor notes

Everything here is for the person running the session. The hard part is the setup before the day: on the day, the lab mostly runs itself.

## A week before

The biggest risk is lost time at the start: a fresh copy of a Unity project takes a long time to open the first time, while Unity imports it. Make sure every laptop has opened the project once before the day.

**The proxy computer** (yours):

- [ ] Set up `vr-lab-proxy` as in its README: Python 3.13, `.venv`, and a `.env` with the API key. Make a **new `PROXY_TOKEN` just for this workshop**, since every participant will see it.
- [ ] Start it with `--host 0.0.0.0` so other laptops can reach it, and add the Windows firewall rule for port 8000 from the README.
- [ ] From a second laptop, open `http://<your-ip>:8000/health` in a browser. It should answer with `"ok": true`.

**The network:**

- [ ] It reaches `api.anthropic.com`. Some school networks block it. If yours does, ask IT to allow it, or route the proxy computer's API traffic through a cloud exit node (see the proxy README).
- [ ] Laptops can reach each other. Guest networks often block this ("client isolation"). The `/health` check above tests it.

**Participant laptops:**

- [ ] Unity 6000.3.28f1 in Unity Hub, and a code editor with C# support.
- [ ] The repo copied and the `unity-project` folder **opened once**, with no red errors in the Console.

**API credit:** about $0.004 per question on Claude Sonnet 5.5, with the proxy's prompt caching. 20 participants asking 40 questions each is about $3.20; keep a few dollars of margin in the Anthropic Console. A burst of 12 simulated students asking at once all got answers (median wait 7.4 s); larger groups haven't been tested. Expect to spend more than this: once each laptop has its own `paint_object`, laptops stop sharing the cached tool list, and every description change in Part 4 starts a new cache.

**Dry run:** ask someone who hasn't seen the lab to follow the [lab guide](lab-guide.md) from start to finish, and note every place they get stuck.

## Run of show

| Minutes | You do | Watch for |
| --- | --- | --- |
| 0–10 | Show the lab in the headset (cast it to the projector): ask for a ball drop, press Release. Then show the same in the Editor with the Console open. Put the proxy token and address on screen. | Anyone whose project isn't open yet. Pair them with a neighbour for now. |
| 10–25 | Part 1. Walk the room; everyone should have a reply by minute 15. | Connection errors (lab guide troubleshooting table). Release not responding after typing. |
| 25–40 | Part 2. Read `RunTurn` together on the projector, following the six-step outline. Ask the Check question out loud. | People reading every line of Unity code. Keep them on the outline. |
| 40–65 | Part 3. Once they've pasted the code, walk through sections 1 to 3 on the projector: the name, the description and the schema. | File and class names that differ. The schema string: inside `@"..."` every quote is doubled (`""type""`), and a single one is a compile error. Adding the component during Play mode, which Unity throws away. |
| 65–80 | Part 4. When most people have broken the description, ask two of them what Claude did. | Expect Claude to keep using the tool after "Does a thing": the name, color list and field descriptions still give it away. That's the lesson, so let people strip clues until it stops, and compare. |
| 80–90 | Part 5: everyone tries challenge 1 (the system prompt); the rest are for afterwards. Then the wrap-up round. | Leave the last 5 minutes for the round, even if challenges are unfinished. |

**If laptops can't reach your proxy on the day:** run the lab on your own computer only (`proxyUrl` stays `http://localhost:8000`) and turn Parts 1 and 4 into a projector demo. Participants can still do Parts 2 and 3; Unity compiles their tool without a connection.

## Problems we hit building the lab

All of these happened while the lab was built in November 2026. Most are fixed in the code now; the rest are setup traps.

| Problem | Fix |
| --- | --- |
| The keys file was saved as `env`, not `.env`. The proxy didn't read it, and git would have committed the key. | Name it `.env`, with the dot. Check with `git status` that it doesn't show up. |
| The headset couldn't reach the proxy: Windows had marked the Wi-Fi as Public and blocked port 8000. | Add the firewall rule from the proxy README. |
| The school network blocked `api.anthropic.com`. | Ask IT to allow it, or route the proxy computer's API traffic through a cloud exit node (proxy README). |
| On one network the headset never found the proxy, so it fell back to `localhost`. | Use a network that lets devices see each other, or set **Proxy Url** by hand. |
| Spawned objects were bright purple on the Quest. | Fixed: **Claude Lab → Add Lab Assistant to Scene** assigns a material the build includes. |
| T was both the test-prompt key and the simulator's trigger, so one press sent two requests. | Keep the **Claude Test Prompt** component unticked. |
| Release stopped responding once after typing in the text box. Not reproduced. | Click in the Game view outside the text box. |
| Windows didn't detect the Quest over USB. | Another USB port on the same computer worked. |
| Voice input wouldn't install on Python 3.15. | Use Python 3.12 or 3.13 for the proxy. |
| After Play mode, the scene sometimes shows unsaved changes nobody made. | Harmless: Unity's UI layout re-sets the panel's sizes. **Don't Save** is safe. |

## Likely questions

| Question | Short answer |
| --- | --- |
| Does Claude see my C# code? | No. It sees each tool's name, description and schema, and the text `Execute` returns. |
| Why a proxy? Why not call Claude from Unity? | The API key would ship inside the app, and anyone could pull it out of a build. The proxy keeps it on one computer and only answers apps that send the class token. |
| Can Claude call two tools at once? | Yes. One reply can hold several `tool_use` requests; `RunTurn` runs each and sends all the results back together. |
| What stops it looping forever? | `maxRounds` (Max Rounds in **Claude Lab → Select Proxy Settings**: a Unity setting, not the proxy's `.env`), 8 by default. After that the panel shows an error and the question is dropped from the conversation. |
| What happens with bad input? | `Execute` returns `ToolResult.Error`, and an exception is caught the same way. Claude sees the message and usually tries again. Range checks in `Execute` (gravity 0–30 m/s², for example) are what keep requests inside the lab. |
| Does it remember earlier questions? | Yes, until **New conversation**. The whole conversation goes to Claude each round, which is why the proxy caches it. |
| Which model is it? | Claude Sonnet 5.5 by default. `CLAUDE_MODEL` in the proxy's `.env` changes it. |
| Is this MCP? | Same idea, different plumbing. MCP is a standard way to offer tools to any AI app over a connection; here the tools live inside the app. The repo also has a Unity MCP server that lets Claude Code drive the Editor, if anyone wants to see the other side. |
| What does it cost? | About $0.004 per question with caching. |

## After the session

- [ ] Change `PROXY_TOKEN` in the proxy's `.env` and restart the proxy. Everyone in the room saw the old one.
- [ ] If you turned on the question log (`LOG_QUESTIONS=1`), turn it off and delete the files in `vr-lab-proxy/logs` once you've read them.
- [ ] Check the API credit used in the Anthropic Console against the estimate above.
- [ ] Write down where people got stuck and what Claude did that surprised them, and update the lab guide.
