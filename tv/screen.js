// The player already owns the clock, audio, art and controls. Report just enough
// state to run the remote. No mic, recordings, scores or arbitrary API calls.
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

export async function connect(player) {
  const { options, listener, gallery, picked, current, patch } = player;
  const screen = Array.from(crypto.getRandomValues(new Uint32Array(4)), n => n.toString(16)).join("-");
  const menu = {
    tunes: options.tunes.map(t => t.id),
    genres: ["", ...options.genres.map(g => g.id)],
    keys: options.keys.map(k => k.id),
    pictures: gallery?.studies ?? [],
    displays: ["art", "notes", "wheel", "still", "sound"]
  };
  // Dispose of the running print, including its worker. A still is the
  // website's preview of that print. Sound alone leaves the screen black.
  const cover = document.createElement("div");
  cover.id = "tv-rest";
  cover.style.cssText = "position:fixed;inset:0;z-index:10000;background:black center/contain no-repeat;cursor:none";
  const unlock = document.createElement("button");
  unlock.textContent = "Play";
  unlock.style.cssText = "position:absolute;inset:0;margin:auto;width:5em;height:2em;border:0;border-radius:2em;background:#ffc263;color:#101619;font-size:5vh";
  unlock.onclick = async () => {
    if (!current().playing && !player.busy()) await player.playOrStop();
    if (current().playing) unlock.remove();
  };
  let resting = "", selected = null;
  const picture = () => selected || player.picture();
  function still() {
    const slug = (picture() || "Wheel").toLowerCase().replace(/[^a-z0-9]+/g, "-");
    cover.style.backgroundImage = resting === "still" ? "url(share/" + slug + ".jpg)" : "none";
  }
  function display(mode) {
    if (mode === "still" || mode === "sound") {
      if (!resting) player.rest(true);
      resting = mode;
      still();
      document.body.append(cover);
      return;
    }
    if (resting) {
      player.rest(false, selected);
      selected = null;
      resting = "";
      cover.remove();
    }
    listener.show(mode);
  }
  function snapshot() {
    const s = current(), { key, shape, evolve, volume } = s.state;
    const [tune, genre] = picked();
    if (s.playing) unlock.remove();
    return {
      playing: s.playing, fading: s.fading, audio: player.context?.state ?? "closed", busy: player.busy(),
      tune, genre, picture: picture(), display: resting || listener.display,
      dropouts: player.dropouts,
      key, tempo: Math.round(50 + 100 * shape.tempo), volume, amount: evolve.size,
      speed: evolve.rate, speeds: s.evolving.speeds && options.evolveRates.map((rate, i) => [rate, s.evolving.speeds[i]]),
      undo: !!s.evolving.history.length
    };
  }
  async function apply({ action, value }) {
    if (player.busy()) throw Error("The player is busy.");
    const [tune, genre, metre] = picked();
    const unit = Number.isFinite(value) && value >= 0 && value <= 1;
    switch (action) {
      case "play":
      case "stop":
        if ((action === "play") !== current().playing) await player.playOrStop();
        if (current().playing !== (action === "play")) {
          if (action === "play" && resting) cover.append(unlock);
          throw Error(action === "play" ? "The TV browser couldn't start audio. Press Play on the TV." : "Couldn't stop the player.");
        }
        return;
      case "tune": if (menu.tunes.includes(value)) return player.pick(value, genre ?? "", metre); break;
      case "genre": if (tune && menu.genres.includes(value)) return player.pick(tune, value, metre); break;
      case "key": if (menu.keys.includes(value)) return patch({ key: value }); break;
      case "tempo": if (Number.isInteger(value) && value >= 50 && value <= 150) return patch({ shape: { tempo: (value - 50) / 100 } }); break;
      case "volume": if (unit) return patch({ volume: value }); break;
      case "display": if (menu.displays.includes(value)) return display(value); break;
      case "picture":
        if (!menu.pictures.includes(value)) break;
        if (resting) { selected = value; still(); return; }
        player.see(value);
        if (listener.wheel) listener.show("art");
        return;
      case "evolve":
        if (typeof value !== "boolean") break;
        if (!!current().state.evolve.rate === value) return;
        return player.setEvolveRate(value ? player.lastRate() : 0);
      case "speed": if (unit) return player.setEvolveRate(value); break;
      case "amount": if (unit) return listener.setAmount(value); break;
      case "once": return player.once();
      case "undo": if (current().evolving.history.length) return player.undo(); break;
    }
    throw Error("That control isn't available.");
  }

  // The server hands out a command once and waits for the next report before
  // answering the remote. A lost connection must never replay a Play or Undo.
  display("still");
  let done = null, fault = null;
  try {
    await player.loaded;
  } catch { fault = "The TV couldn't load the player."; }
  let contact = performance.now();
  while (true) {
    const controller = new AbortController(), timer = setTimeout(() => controller.abort(), 4000);
    try {
      const reply = await fetch("screen", {
        method: "POST", headers: { "Content-Type": "application/json", "X-MC": "1" },
        body: JSON.stringify({ screen, menu, state: snapshot(), done, fault }), signal: controller.signal
      });
      if (!reply.ok) throw Error("Waiting for the TV service.");
      const command = await reply.json();
      contact = performance.now();
      done = null;
      if (!command) continue;
      done = { id: command.id };
      try { await apply(command); }
      catch (e) { done.error = e.message; }
    } catch {
      // A sleeping phone is fine. If the local service itself goes away,
      // stop a performance that no remote can reach.
      if (performance.now() - contact > 4000 && current().playing && !player.busy()) await player.playOrStop();
      await wait(1000);
    } finally { clearTimeout(timer); }
  }
}
