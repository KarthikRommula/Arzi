# How to start Arzi

Arzi runs as two programs that work together:

| Program | What it does | Command |
|---|---|---|
| **web** | Serves the app at http://localhost:8000 and hands out call tokens | `arzi-web` |
| **agent** | The voice assistant that joins each call | `arzi-agent` |

Both need the same three LiveKit keys. You can start them with **Docker** (one command) or
**locally with uv** (two terminals, best while developing).

---

## 1. Get your LiveKit keys (once)

1. Sign in at https://cloud.livekit.io and open your project. The free Build plan is enough.
2. Go to **Settings → Keys**, create a key, and copy these three values:
   - the **URL** (looks like `wss://your-project.livekit.cloud`)
   - the **API key** (starts with `API`)
   - the **API secret**
3. In the project folder, create your `.env` from the example:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

4. Fill in the three lines and save the file:

   ```
   LIVEKIT_URL=wss://your-project.livekit.cloud
   LIVEKIT_API_KEY=<your-api-key>
   LIVEKIT_API_SECRET=<your-api-secret>
   ```

   Leave the other lines as they are; they have working defaults. `.env` is gitignored, so it
   never reaches GitHub. Never paste these keys into chat, code or screenshots.

---

## 2a. Start with Docker (simplest)

You need **Docker Desktop**, running.

```powershell
docker compose up --build
```

Wait until the agent's log shows `registered worker`, then open **http://localhost:8000**.

To stop it, press `Ctrl+C`, then:

```powershell
docker compose down
```

---

## 2b. Start locally with uv (for development)

You need **uv** (`winget install astral-sh.uv`). uv installs Python 3.14 for you.

Install the dependencies once:

```powershell
uv sync
```

**Terminal 1: the web server**

```powershell
uv run arzi-web
```

Wait for `Uvicorn running on http://0.0.0.0:8000`.

**Terminal 2: the voice agent**

```powershell
uv run arzi-agent dev
```

Wait for `registered worker {"agent_name": "arzi", ...}`.

Open **http://localhost:8000**. To stop, press `Ctrl+C` in each terminal.

After changing Python code, restart the terminal that runs it: the agent for anything in
`src/arzi/agent/`, the web server for `src/arzi/web/`. Changes to the page itself
(`src/arzi/web/static/`) only need a browser refresh (`Ctrl+Shift+R`).

---

## 3. Check that everything works

1. **Is the web server ready?** Open http://localhost:8000/api/config in the browser. You should
   see `"live":true`. If it says `"live":false, "reason":"keys_not_set"`, the web server cannot
   see your LiveKit keys (see Troubleshooting).
2. **Make a call:**
   1. On the home page, tap the **big green mic** and allow the microphone.
   2. Arzi greets you and asks which language you want.
   3. Answer, then tell it your problem.
3. **Watch the agent terminal.** A new call shows up there as a job. If nothing appears when
   you tap the mic, the agent is not running or is using different keys.

---

## 4. Try it on a phone

Browsers only allow the microphone on **https** pages or on `localhost`. So
`http://<your-computer-ip>:8000` opens on a phone, but the mic will be blocked. Two ways
around it:

- **An HTTPS tunnel.** For example, with Cloudflare's free tunnel:

  ```powershell
  winget install Cloudflare.cloudflared
  cloudflared tunnel --url http://localhost:8000
  ```

  Open the `https://….trycloudflare.com` link it prints on the phone. Keep both Arzi programs
  running on your computer while you use it.
- **Deploy it** to a host with HTTPS, using the same `docker-compose.yml` and the same three
  keys as environment variables.

---

## Troubleshooting

| What you see | What to do |
|---|---|
| Home screen says the voice assistant is **not set up** | The web server has no LiveKit keys. Check `.env` is in the project folder (next to `pyproject.toml`) and has all three `LIVEKIT_` lines, then restart the web server. |
| Tapping the mic says Arzi **could not connect** | The agent did not join within 15 seconds. Make sure the agent is running and shows `registered worker`, and that it uses the same `.env`. |
| Agent log says `LiveKit keys not set: the voice agent is idle` | Same as above: the agent cannot see the keys. |
| The browser never asks for the microphone, or the mic stays silent | Allow the microphone for `localhost:8000` (padlock icon in the address bar → Site settings → Microphone → Allow), then refresh. |
| `address already in use` on port 8000 | Another copy is running. Stop it, or find it with `Get-NetTCPConnection -LocalPort 8000` and end that process. |
| `uv sync` fails with **"being used by another process"** | A running `arzi-web` or `arzi-agent` locks its files. Stop both, then run `uv sync` again. |
| Docker: `Cannot connect to the Docker daemon` | Start Docker Desktop and wait until it says it is running. |
| The guide speaks with no sound | The guide's voice needs the LiveKit keys. Without them it shows the pictures and text only. |
