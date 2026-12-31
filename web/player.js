// Public in-page controls. See player.md for the compatibility contract.
// No transport or polling here. Each call reads the same player as the page.
export function playerAPI(player) {
  const { options, current, picked, patch, synth } = player;
  let initialized = false, pending = false, failed = null;
  const tunes = options.tunes.map(t => t.id);
  const genres = ["", ...options.genres.map(g => g.id)];
  const keys = options.keys.map(k => k.id);
  const pictures = () => player.gallery?.studies ?? [];
  const displays = ["art", "notes", "wheel", "still", "sound"];
  function menu() {
    return {
      tunes: [...tunes], genres: [...genres], keys: [...keys],
      pictures: [...pictures()], displays: pictures().length ? [...displays] : ["wheel", "still", "sound"]
    };
  }
  function status() {
    const s = current(), { key, shape, volume, evolve } = s.state;
    const [tune = null, genre = null] = picked();
    const labels = s.evolving.speeds;
    return {
      ready: initialized, busy: pending || player.busy(),
      playing: s.playing, fading: s.fading, audio: synth.engine?.context?.state ?? "closed",
      tune, genre, key, tempo: Math.round(50 + 100 * shape.tempo), volume,
      picture: player.picture ?? null, display: player.display,
      fault: failed || player.fault || s.error || null, dropouts: synth.dropouts,
      amount: evolve.size, speed: evolve.rate, undo: !!s.evolving.history.length,
      speeds: labels ? options.evolveRates.map((rate, i) => [rate, labels[i]]) : null
    };
  }

  function apply(action, value) {
    const [tune, genre, metre] = picked();
    const unit = Number.isFinite(value) && value >= 0 && value <= 1;
    switch (action) {
      case "play":
      case "stop":
        if ((action === "play") !== current().playing) return player.playOrStop();
        return;
      case "tune": if (tunes.includes(value)) return player.pick(value, genre ?? "", metre); break;
      case "genre": if (tune && genres.includes(value)) return player.pick(tune, value, metre); break;
      case "key": if (keys.includes(value)) return patch({ key: value }); break;
      case "tempo":
        if (Number.isInteger(value) && value >= 50 && value <= 150) return patch({ shape: { tempo: (value - 50) / 100 } });
        break;
      case "volume": if (unit) return patch({ volume: value }); break;
      case "display": if (displays.includes(value)) return player.show(value); break;
      case "picture": if (pictures().includes(value)) return player.select(value); break;
      case "evolve":
        if (typeof value !== "boolean") break;
        if (!!current().state.evolve.rate === value) return;
        return player.setEvolveRate(value ? player.lastRate() : 0);
      case "speed": if (unit) return player.setEvolveRate(value); break;
      case "amount": if (unit) return player.setAmount(value); break;
      case "once": return player.once();
      case "undo": if (current().evolving.history.length) return player.undo(); break;
    }
    throw Error("Unknown command, unavailable choice or invalid value.");
  }

  const answer = error => ({ ok: !error, error, state: status() });
  async function command(action, value) {
    if (!initialized) return answer(failed || "The player is not ready.");
    if (pending || player.busy()) return answer("The player is busy.");
    pending = true;
    let error = null;
    try {
      // Start audio synchronously in the calling gesture. The same operations
      // also serve UI handlers, which report failures on the page.
      const result = await apply(action, value);
      if (result instanceof Error) throw result;
      if ((action === "play" || action === "stop") && current().playing !== (action === "play")) {
        throw Error(current().error || "The player could not change playback.");
      }
    } catch (e) {
      error = e.message || String(e);
    } finally { pending = false; }
    return answer(error);
  }
  const ready = player.loaded.then(() => { initialized = true; }, e => {
    failed = e.message || String(e);
  }).then(status);
  return Object.freeze({ api: player.api, ready, status, menu, command });
}
