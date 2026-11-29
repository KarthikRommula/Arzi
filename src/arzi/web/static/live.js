// Live mode: a real-time voice conversation with the Arzi agent over LiveKit.
// The agent pushes state with the "arzi.state" RPC; taps go back with the "arzi.ui" RPC.
const LK = () => window.LivekitClient;
const AGENT_WAIT_MS = 15000;

export class LiveEngine {
  constructor(hooks) {
    this.h = hooks;
    this.room = null;
    this.agentIdentity = null;
    this.micOn = true;
    this.live = true;
    this.connected = false;
  }

  async start({ resume }) {
    if (!LK()) throw new Error("livekit-client did not load");
    this.h.setMic("connecting");
    const current = this.h.current();
    const res = await fetch("/api/session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language: this.h.lang(), chosen: !!this.h.langChosen?.(), resume: resume ? current.state : null }),
    });
    const session = await res.json();
    if (session.mode !== "live") throw new Error("live not available: " + session.reason);

    const { Room, RoomEvent, Track } = LK();
    const room = new Room({ adaptiveStream: true, dynacast: true });
    this.room = room;
    let agentReady;
    const agentArrived = new Promise((resolve) => { agentReady = resolve; });

    room.registerRpcMethod("arzi.state", async (data) => {
      this.agentIdentity = data.callerIdentity;
      agentReady();
      try { this.h.onUpdate(JSON.parse(data.payload)); } catch (err) { console.warn(err); }
      return "ok";
    });

    room.registerTextStreamHandler("lk.transcription", async (reader, participantInfo) => {
      const role = participantInfo.identity === room.localParticipant.identity ? "user" : "arzi";
      const id = reader.info.attributes?.["lk.segment_id"] || reader.info.id;
      let text = "";
      for await (const chunk of reader) {
        text += chunk;
        this.h.addTurn(role, text, { interim: true, id });
      }
      if (text.trim()) this.h.addTurn(role, text, { id });
    });

    room.on(RoomEvent.TrackSubscribed, (track) => {
      if (track.kind === Track.Kind.Audio) {
        const el = track.attach();
        el.dataset.arzi = "agent-audio";
        document.body.appendChild(el);
        agentReady();
      }
    });
    room.on(RoomEvent.ParticipantAttributesChanged, (changed, participant) => {
      const state = changed["lk.agent.state"];
      if (!state || participant === room.localParticipant) return;
      this.agentIdentity = participant.identity;
      agentReady();
      if (!this.micOn) return this.h.setMic("muted");
      const map = { listening: "listening", thinking: "thinking", speaking: "speaking" };
      this.h.setMic(map[state] || "idle");
    });
    room.on(RoomEvent.Disconnected, () => { this.connected = false; this.h.onEnded(); });
    // The agent hanging up (time limit, or it stopped) ends the call too; otherwise the page
    // would sit in an empty room still saying "your turn".
    room.on(RoomEvent.ParticipantDisconnected, (participant) => {
      if (participant.identity === this.agentIdentity || participant.isAgent) this.stop();
    });

    await room.connect(session.url, session.token);
    await room.startAudio();
    await room.localParticipant.setMicrophoneEnabled(true);
    this.connected = true;

    // If the agent never joins, give up and let the app fall back to simple mode.
    const timedOut = await Promise.race([
      agentArrived.then(() => false),
      new Promise((resolve) => setTimeout(() => resolve(true), AGENT_WAIT_MS)),
    ]);
    if (timedOut) throw new Error("voice agent did not join");
  }

  findAgent() {
    if (this.agentIdentity) return this.agentIdentity;
    for (const p of this.room?.remoteParticipants?.values() || []) {
      if (p.isAgent || p.identity.startsWith("agent")) return (this.agentIdentity = p.identity);
    }
    return null;
  }

  async ui(msg) {
    const dest = this.findAgent();
    if (!this.room || !dest) return;
    try {
      await this.room.localParticipant.performRpc({
        destinationIdentity: dest, method: "arzi.ui", payload: JSON.stringify(msg),
      });
    } catch (err) {
      console.warn("rpc failed", err);
    }
  }

  async micTapped() {
    if (!this.room) return;
    this.micOn = !this.micOn;
    await this.room.localParticipant.setMicrophoneEnabled(this.micOn);
    this.h.setMic(this.micOn ? "listening" : "muted");
    const icon = document.querySelector("#micIcon use");
    icon?.setAttribute("href", this.micOn ? "#i-mic" : "#i-mic-off");
    document.getElementById("micBtn")?.classList.toggle("off", !this.micOn);
  }

  selectParagraph(index) { this.ui({ type: "select_paragraph", index: index ?? -1 }); }
  listen() { this.ui({ type: "listen" }); }
  editByVoice(selected) { this.ui({ type: "edit", index: selected ?? -1 }); }

  async stop() {
    this.connected = false;
    try { await this.room?.disconnect(); } catch { /* ignore */ }
    document.querySelectorAll('[data-arzi="agent-audio"]').forEach((el) => el.remove());
    this.room = null;
  }
}
