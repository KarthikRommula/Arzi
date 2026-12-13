// Website call: a voice call with the Arzi agent hosted on Sarvam, filed under the typed number.
// Audio goes between the browser and Sarvam; our server only signs the session (it holds the key)
// and pushes the letter and facts to this page as the agent's tools change them.
import { TurnMerger } from "./transcript.js";

const SDK_URL ="https://esm.sh/sarvam-conv-ai-sdk@0.0.42/browser";
const POLL_MS = 2000;

export class CallInProgress extends Error {}
export class BadNumber extends Error {}

export class SarvamEngine {
  constructor(hooks) {
    this.h = hooks;
    this.agent = null;
    this.phone = null;
    this.live = true;
    this.connected = false;
    this.muted = false;
    this.events = null;
    this.pollTimer = null;
    this.ended = false;
    this.turns = new TurnMerger();
  }

  async start() {
    this.phone = this.h.phone();
    this.h.setMic("connecting");
    const res = await fetch("/api/web/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ phone: this.phone }),
    });
    if (res.status === 409) throw new CallInProgress();
    if (res.status === 422) throw new BadNumber();
    if (!res.ok) throw new Error(`could not start the call: ${res.status}`);
    const call = await res.json();
    this.phone = call.phone;
    this.watch();

    const sdk = await import(SDK_URL);
    this.agent = new sdk.ConversationAgent({
      apiKey: "",
      platform: "browser",
      baseUrl: `${location.origin}/api/sarvam/`,
      config: {
        user_identifier_type: "custom",
        user_identifier: call.phone,
        org_id: call.org_id,
        workspace_id: call.workspace_id,
        app_id: call.app_id,
        interaction_type: sdk.InteractionType.CALL,
        input_sample_rate: 16000,
        output_sample_rate: 16000,
        agent_variables: { caller_phone: call.phone },
      },
      audioInterface: new sdk.BrowserAudioInterface(),
      // the caller's turn arrives again and again as it grows: one line, updated (transcript.js)
      transcriptCallback: async (msg) => {
        if (!msg?.content) return;
        const turn = this.turns.push(msg.role === "user" ? "user" : "arzi", msg.content);
        if (turn) this.h.addTurn(turn.role, turn.text, { id: turn.id });
      },
      stateCallback: (state) => this.onState(state),
      endCallback: async () => this.finish(),
    });
    await this.agent.start();
    const ok = await this.agent.waitForConnect(15);
    if (!ok) throw new Error("the voice service did not answer");
    this.connected = true;
  }

  onState(state) {
    if (state === "listening") this.h.setMic(this.muted ? "muted" : "listening");
    else if (state === "speaking") this.h.setMic("speaking");
    else if (state === "connecting" || state === "connected") this.h.setMic("connecting");
    else if (state === "error") this.finish();
  }

  /** The letter and facts, pushed by the server; falls back to asking every 2 s. */
  watch() {
    const url = `/api/live/${encodeURIComponent(this.phone)}`;
    try {
      this.events = new EventSource(url);
      this.events.onmessage = (e) => {
        try { this.apply(JSON.parse(e.data)); } catch (err) { console.warn(err); }
      };
      this.events.onerror = () => {
        this.events?.close();
        this.events = null;
        this.poll(url + "/now");
      };
    } catch {
      this.poll(url + "/now");
    }
  }

  poll(url) {
    if (this.pollTimer || this.ended) return;
    this.pollTimer = setInterval(async () => {
      try { this.apply(await (await fetch(url)).json()); } catch { /* try again next tick */ }
    }, POLL_MS);
  }

  apply(payload) {
    if (payload && payload.state) this.h.onUpdate(payload);
  }

  micTapped() {
    if (!this.agent) return;
    this.muted = !this.muted;
    if (this.muted) this.agent.mute(); else this.agent.unmute();
    this.h.setMic(this.muted ? "muted" : "listening");
  }

  // During a call the person asks Arzi aloud to read the letter.
  listen() { this.h.setStatus(this.h.say("askArziToRead")); }

  async finish() {
    if (this.ended) return;
    this.ended = true;
    this.connected = false;
    clearInterval(this.pollTimer);
    this.pollTimer = null;
    // One last look at the letter, then stop listening for updates.
    try { this.apply(await (await fetch(`/api/live/${encodeURIComponent(this.phone)}/now`)).json()); } catch { /* ignore */ }
    this.events?.close();
    this.events = null;
    fetch("/api/web/end", { method: "POST" }).catch(() => {});
    this.h.onEnded();
  }

  async stop() {
    try { await this.agent?.stop(); } catch (err) { console.warn(err); }
    this.agent = null;
    await this.finish();
  }
}
