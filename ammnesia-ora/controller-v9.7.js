// Ammnesia v9.7 CANDIDATE (not uploaded; smoke/scrimmage pending) —
// v9.6 + ONE change: owner-aware objective score. Diagnosis 19 Dec 2026:
// ranked total 82/100, v9.6 rating 820 (21 sets W9 L8 D4) vs
// house-starter 848 — below bounty threshold. Median score improved vs
// v9.5 (4568 vs 1612) and blowouts fell (8/21 vs 15/27), but 33 of 42
// games still ended hill_locked. pickObjective ignored ownership: the
// squad masses on the nearest heavy hill even when the enemy already
// holds it, while winnable neutral hills are taken uncontested.
// Change: neutral hills x1, our capturing/contested hill x1.3 (finish
// the lock), enemy-held hills x0.35 (only when nothing better exists).
// Scrimmage baseline v9.6 holder 2026 re-confirmed 19 Dec: 0.5-1.5,
// score 0-7428, blocked 212, damage 827, unitsLost 6. API then returned
// 429, so v9.7 smoke/scrimmage/upload are pending rate-limit recovery
// and user approval — do not claim tested.
// Ammnesia v9.6 (active since 18 Dec 2026) —
// v9.5 + ONE change: squad objective focus. Diagnosis 18 Dec 2026:
// v9.5 rating 851 (27 sets W8 L11 D8) vs house-starter 853, equilibrium
// far below v9.4's 956. All 30 lost games were hill_locked (never
// eliminated); 15/27 sets blowouts (our score <20% of opponent, median
// 1612 vs 9346). Combat survival is fine; we lose the hill race while
// the same-kind spread penalty fragments scouts/MBT across hills.
// Change: one shared objective score for every unit and no spread
// penalty, so the squad masses on one hill and locks it.
// Ammnesia v9.5 — v9.4 + ONE anti-blocked change: steering fan-out
// lookahead 1.6 -> 2.6 tiles (do not enter bridge dead-ends) and unstick
// direction alternates per blocked episode instead of always same turn.
// Diagnosis: bridge blocked_share 16.7% identical v9.2-v9.4, holder
// scrimmage blocked 817 ticks, brawler 975 ticks.
// Ammnesia v9 — original controller for battle.training Armor.
// v8 + ONE anti-hunter change: formation cohesion leash. Diagnosis vs
// house-hunter seed 777 (v8): lost 0-2, unitsLost 8 (squad wiped both
// games), scouts died at tick 184-661 far from support, accuracy 14/38.
// Hunters pick off isolated units, so scouts/artillery may not stray
// beyond leash range of the nearest living MBT while contacts are near:
// they fall back toward the MBT instead of racing objectives or chasing
// counter targets alone.
// v6o base (per-objective BFS fields, regroup, scout/MBT roles, counter
// attack) plus ONE experiment: artillery hill-denial replacing a scout
// (first draft candidate that fits the 12-point budget from real
// draft.costs), shared focus-fire burst target, and lead-aim.
const FP = 65536;
const FULL = 4096;
let rules, map, side, centre;
function dist(ax, ay, bx, by) { return Math.hypot(bx - ax, by - ay); }
function angleTo(ax, ay, bx, by) { return Math.round((Math.atan2(by - ay, bx - ax) / (2 * Math.PI)) * FULL) & (FULL - 1); }
function angDiff(a, b) { const d = (b - a) & (FULL - 1); return d > FULL / 2 ? d - FULL : d; }
function passable(x, y) {
  const tx = Math.floor(x / FP), ty = Math.floor(y / FP);
  if (tx < 0 || ty < 0 || tx >= map.width || ty >= map.height) return false;
  return ((rules.terrainSpeed || [])[map.terrain[ty * map.width + tx]] ?? 0) > 0;
}
function hpRatio(u) { return u.maxHp ? u.hp / u.maxHp : (u.hp ?? 100) / 100; }

// --- Per-objective coarse BFS fields (GS=2, cached on objective change) ---
let fields = [], fieldSig = "", fieldTick = -999;
const GS = 2;
function buildOneField(ob) {
  const W = Math.ceil(map.width / GS), H = Math.ceil(map.height / GS);
  const f = new Int32Array(W * H).fill(-1);
  const q = new Int32Array(W * H); let qh = 0, qt = 0;
  const tx = Math.floor(ob.x / FP / GS), ty = Math.floor(ob.y / FP / GS);
  if (tx >= 0 && ty >= 0 && tx < W && ty < H) { f[ty * W + tx] = 0; q[qt++] = ty * W + tx; }
  if (!qt) { const c = Math.floor(H / 2) * W + Math.floor(W / 2); f[c] = 0; q[qt++] = c; }
  const ts = rules.terrainSpeed || [];
  const ok = (cx, cy) => (ts[map.terrain[(cy * GS) * map.width + cx * GS]] ?? 0) > 0;
  while (qh < qt) {
    const cur = q[qh++], cx = cur % W, cy = (cur / W) | 0, d = f[cur] + 1;
    if (cx > 0 && f[cur - 1] < 0 && ok(cx - 1, cy)) { f[cur - 1] = d; q[qt++] = cur - 1; }
    if (cx < W - 1 && f[cur + 1] < 0 && ok(cx + 1, cy)) { f[cur + 1] = d; q[qt++] = cur + 1; }
    if (cy > 0 && f[cur - W] < 0 && ok(cx, cy - 1)) { f[cur - W] = d; q[qt++] = cur - W; }
    if (cy < H - 1 && f[cur + W] < 0 && ok(cx, cy + 1)) { f[cur + W] = d; q[qt++] = cur + W; }
  }
  return f;
}
function buildFields(objectives) {
  fields = (objectives || []).map(buildOneField);
}
function fieldGoal(u, field) {
  if (!field) return null;
  const W = Math.ceil(map.width / GS), H = Math.ceil(map.height / GS);
  const tx = Math.floor(u.x / FP / GS), ty = Math.floor(u.y / FP / GS);
  let best = null, bestD = Infinity;
  for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
    const nx = tx + dx, ny = ty + dy;
    if (nx < 0 || ny < 0 || nx >= W || ny >= H) continue;
    const d = field[ny * W + nx];
    if (d >= 0 && d < bestD) { bestD = d; best = [(nx * GS + 1) * FP, (ny * GS + 1) * FP]; }
  }
  return best;
}

// Squad objective focus (v9.6) + owner-aware score (v9.7): every unit
// scores hills identically (weight^1.5 / (1+distance)) with NO spread
// penalty, so the squad converges on one hill — but ownership now
// matters: prefer winnable neutral hills and finishing our own lock
// over assaulting a hill the enemy already holds.
function pickObjective(o, u) {
  let best = null, bestScore = -1, bestIdx = -1;
  const obs = o.objectives || [];
  for (let i = 0; i < obs.length; i++) {
    const ob = obs[i];
    if (ob.owner === side && ob.state === "held") continue;
    const d = dist(u.x, u.y, ob.x, ob.y) / FP;
    const w = ob.weight || 1;
    const ownerFactor = ob.owner === side ? 1.3
      : (ob.owner === null || ob.owner === undefined) ? 1 : 0.35;
    const score = ownerFactor * Math.pow(w, 1.5) / (1 + d);
    if (score > bestScore) { bestScore = score; best = ob; bestIdx = i; }
  }
  return best ? { ob: best, idx: bestIdx } : null;
}

const blockedEpisodes = {}; // unit id -> count, for alternating unstick
function steerOrder(order, u, spec, goal) {
  let want = angleTo(u.x, u.y, goal[0], goal[1]);
  const offsets = [0, 256, -256, 512, -512, 853, -853, 1280, -1280];
  for (const off of offsets) {
    const a = (want + off) & (FULL - 1);
    const rad = (a / FULL) * 2 * Math.PI;
    if (passable(u.x + Math.cos(rad) * FP * 1.6, u.y + Math.sin(rad) * FP * 1.6) &&
        passable(u.x + Math.cos(rad) * FP * 2.6, u.y + Math.sin(rad) * FP * 2.6)) { want = a; break; }
  }
  const d = angDiff(u.heading, want);
  const turn = spec.turnRate || 64;
  order.steer = Math.max(-FP, Math.min(FP, Math.round((d / turn) * FP)));
  order.throttle = Math.abs(d) > 640 ? Math.round(FP * 0.25) : FP;
  if (u.blocked) {
    if (!u._wasBlocked) blockedEpisodes[u.id] = (blockedEpisodes[u.id] || 0) + 1;
    u._wasBlocked = true;
    order.throttle = -FP;
    order.steer = (blockedEpisodes[u.id] % 2 === 0) ? -FP : FP;
  } else u._wasBlocked = false;
}

// --- Counter attack state machine: hold -> counter -> hold/retreat ---
let phase = "hold", phaseStart = 0, counterTargetId = null, homeIdx = -1;
let prevOwners = [], counterStats = { triggered: 0, aborted: 0, retreats: 0 };
const waitState = {}; // unit id -> {key, since} regroup waiting
const seen = new Map(); // contact id -> {x,y,tick} for lead-aim velocity

function updatePhase(o, healthy, contacts) {
  const obs = o.objectives || [];
  homeIdx = obs.findIndex(ob => ob.owner === side && ob.state === "held");
  const enemyLostHill = obs.some((ob, i) =>
    prevOwners[i] !== undefined && prevOwners[i] !== side && prevOwners[i] !== null &&
    ob.owner !== prevOwners[i]);
  prevOwners = obs.map(ob => ob.owner);

  if (phase === "counter") {
    const target = contacts.find(c => c.id === counterTargetId);
    const timedOut = o.tick - phaseStart > 300;
    const lostEdge = contacts.length > healthy.length;
    if (!target || timedOut || lostEdge || healthy.length < 2) {
      counterStats.aborted++;
      phase = (lostEdge || healthy.length < 2) ? "retreat" : "hold";
      if (phase === "retreat") counterStats.retreats++;
      phaseStart = o.tick; counterTargetId = null;
    }
    return;
  }
  if (phase === "retreat") {
    if (o.tick - phaseStart > 150 || contacts.length === 0) { phase = "hold"; phaseStart = o.tick; }
    return;
  }
  // hold: look for a counter trigger
  if (healthy.length < 2 || contacts.length === 0) return;
  let trigger = null;
  for (const c of contacts) {
    const isolated = !contacts.some(k => k.id !== c.id && dist(c.x, c.y, k.x, k.y) < 8 * FP);
    const near = healthy.filter(u => dist(u.x, u.y, c.x, c.y) < 14 * FP).length;
    if ((isolated && near >= 2) || hpRatio(c) < 0.35) { trigger = c; break; }
  }
  if (!trigger && healthy.length > contacts.length) {
    trigger = contacts.slice().sort((a, b) => hpRatio(a) - hpRatio(b))[0];
  }
  if (!trigger && enemyLostHill) {
    trigger = contacts.slice().sort((a, b) =>
      dist(a.x, a.y, centre[0], centre[1]) - dist(b.x, b.y, centre[0], centre[1]))[0];
  }
  if (trigger) {
    phase = "counter"; phaseStart = o.tick;
    counterTargetId = trigger.id; counterStats.triggered++;
  }
}

globalThis.controller = {
  draft(h) {
    const d = h.draft;
    if (!d) return undefined;
    const candidates = [
      ["artillery", "mbt", "scout", "scout"],
      ["artillery", "missile", "scout", "scout"],
      ["artillery", "mbt", "mbt", "scout"],
      ["missile", "mbt", "scout", "scout"],
      ["mbt", "mbt", "scout", "scout"],
    ];
    for (const pick of candidates) {
      const cost = pick.reduce((c, k) => c + (d.costs[k] ?? 99), 0);
      if (cost <= d.budget && pick.every(k => (d.roster || []).includes(k))) return pick;
    }
    return undefined;
  },

  hello(h) {
    rules = h.rules; map = h.map; side = h.side;
    centre = [Math.floor(map.width / 2) * FP + FP / 2, Math.floor(map.height / 2) * FP + FP / 2];
    phase = "hold"; phaseStart = 0; counterTargetId = null; prevOwners = [];
  },

  tick(o) {
    const obs = o.objectives || [];
    const sig = obs.map(ob => String(ob.owner) + ob.state).join("|");
    if (sig !== fieldSig || o.tick - fieldTick > 400) {
      buildFields(obs); fieldSig = sig; fieldTick = o.tick;
    }
    const contacts = o.contacts || [];
    const alive = o.units.filter(u => u.alive);
    const healthy = alive.filter(u => hpRatio(u) >= 0.3);
    updatePhase(o, healthy, contacts);
    for (const c of contacts) {
      const prev = seen.get(c.id);
      if (prev && o.tick > prev.tick) { c.vx = (c.x - prev.x) / (o.tick - prev.tick); c.vy = (c.y - prev.y) / (o.tick - prev.tick); }
      else { c.vx = 0; c.vy = 0; }
      seen.set(c.id, { x: c.x, y: c.y, tick: o.tick });
    }
    // Focus-fire burst: weakest contact that >=2 healthy units can reach.
    let burstTarget = null, burstScore = Infinity;
    for (const c of contacts) {
      const reach = healthy.filter(u => {
        const g = (rules.units[u.kind] || {}).gun || {};
        return g.maxRange && dist(u.x, u.y, c.x, c.y) <= g.maxRange;
      }).length;
      if (reach >= 2) {
        const score = (c.hp ?? 100) - reach * 15;
        if (score < burstScore) { burstScore = score; burstTarget = c; }
      }
    }

    const home = homeIdx >= 0 ? obs[homeIdx] : null;
    const counterTarget = phase === "counter"
      ? contacts.find(c => c.id === counterTargetId) : null;
    // Guard: nearest healthy MBT stays on our locked hill during counter.
    let guardId = null;
    if (phase === "counter" && home && contacts.length > 1) {
      const mbts = healthy.filter(u => u.kind === "mbt")
        .sort((a, b) => dist(a.x, a.y, home.x, home.y) - dist(b.x, b.y, home.x, home.y));
      if (mbts.length) guardId = mbts[0].id;
    }

    const units = [];
    for (const u of alive) {
      const spec = rules.units[u.kind] || {};
      const gun = spec.gun || {};
      const order = { id: u.id };
      const hurt = hpRatio(u) < 0.3;

      // Targeting: shared focus target during counter, else nearest-first.
      let target = null, targetDist = Infinity, targetScore = Infinity;
      if (counterTarget && !hurt && u.id !== guardId) {
        target = counterTarget; targetDist = dist(u.x, u.y, target.x, target.y);
      } else if (burstTarget && !hurt && gun.maxRange &&
                 dist(u.x, u.y, burstTarget.x, burstTarget.y) <= gun.maxRange) {
        target = burstTarget; targetDist = dist(u.x, u.y, target.x, target.y);
      } else {
        for (const c of contacts) {
          const d = dist(u.x, u.y, c.x, c.y);
          const score = d / FP + (c.hp ?? 100) * 0.02;
          if (score < targetScore) { targetScore = score; target = c; targetDist = d; }
        }
      }

      let goal = null, goalField = null;
      if (u.kind === "artillery" && !hurt) {
        // Hill denial from the back line: keep inside indirect range of the
        // contested objective, never inside min-range of a contact.
        const pick = pickObjective(o, u);
        const nearest = contacts.length
          ? Math.min(...contacts.map(c => dist(u.x, u.y, c.x, c.y))) : Infinity;
        const minSafe = (gun.minRange || 4 * FP) + 2 * FP;
        if (nearest < minSafe) {
          const c = contacts.slice().sort((a, b) =>
            dist(u.x, u.y, a.x, a.y) - dist(u.x, u.y, b.x, b.y))[0];
          goal = [u.x * 2 - c.x, u.y * 2 - c.y]; // back away, keep firing
        } else if (pick) {
          const dOb = dist(u.x, u.y, pick.ob.x, pick.ob.y);
          const want = (gun.maxRange || 14 * FP) * 0.75;
          if (dOb > want) { goal = [pick.ob.x, pick.ob.y]; goalField = fields[pick.idx]; }
          else goal = null; // in denial position: hold and shell the hill
        } else goal = centre;
      } else if (hurt && target && targetDist < (gun.maxRange || 6 * FP)) {
        goal = [u.x * 2 - target.x, u.y * 2 - target.y];
      } else if (phase === "retreat" && home) {
        goal = [home.x, home.y]; goalField = fields[homeIdx];
      } else if (counterTarget && !hurt && u.id === guardId && home) {
        goal = [home.x, home.y]; goalField = fields[homeIdx];
      } else if (counterTarget && !hurt) {
        // Anti-overextend: do not chase beyond radius from home hill.
        const homeDist = home ? dist(u.x, u.y, home.x, home.y) / FP : 0;
        const limit = u.kind === "scout" ? 22 : 18;
        if (home && homeDist > limit && targetDist > (gun.maxRange || 0)) {
          goal = [home.x, home.y]; goalField = fields[homeIdx];
        } else if (u.kind === "mbt" && targetDist > (gun.maxRange || 0)) {
          // MBT pair push: front MBT waits briefly if partner is far behind.
          const partner = healthy.find(t => t.kind === "mbt" && t.id !== u.id && t.id !== guardId);
          const partnerDist = partner ? dist(partner.x, partner.y, counterTarget.x, counterTarget.y) : 0;
          if (partner && partnerDist > targetDist + 8 * FP && targetDist < 10 * FP) {
            goal = null; // hold position, keep firing if able
          } else {
            goal = [counterTarget.x, counterTarget.y];
          }
        } else {
          goal = [counterTarget.x, counterTarget.y]; // scout chase / MBT push
        }
      } else if (target && gun.mode === "direct" && targetDist < (gun.maxRange || 0) * 0.45 && u.kind === "mbt") {
        goal = null; // point-blank: hold and shoot
      } else {
        const pick = pickObjective(o, u);
        if (pick) {
          goal = [pick.ob.x, pick.ob.y]; goalField = fields[pick.idx];
          // Regroup before pushing an enemy-held hill alone.
          const enemyHeld = pick.ob.owner !== side && pick.ob.owner !== null && pick.ob.owner !== undefined;
          // Hill presence: if we are on/near the objective we picked, STAY
          // on it (capture/hold beats chasing). Scouts and MBT sit; only
          // leave for hurt retreat handled above.
          if (u.kind !== "artillery" && dist(u.x, u.y, pick.ob.x, pick.ob.y) <= 3.5 * FP &&
              contacts.every(c => dist(c.x, c.y, pick.ob.x, pick.ob.y) > 5 * FP || hpRatio(u) >= 0.3)) {
            goal = null;
          }
          const myDist = dist(u.x, u.y, pick.ob.x, pick.ob.y) / FP;
          const mateNear = alive.some(t => t.id !== u.id &&
            dist(t.x, t.y, pick.ob.x, pick.ob.y) / FP <= 6);
          if (goal && enemyHeld && !mateNear && myDist <= 10 && myDist > 4) {
            const key = "ob" + pick.idx;
            if (!waitState[u.id] || waitState[u.id].key !== key) {
              waitState[u.id] = { key, since: o.tick };
            }
            if (o.tick - waitState[u.id].since < 200) goal = null; // wait for a partner
          } else if (waitState[u.id]) {
            delete waitState[u.id];
          }
        } else {
          goal = centre;
        }
      }

      // Anti-hunter cohesion leash (v9): fragile units (scout/artillery)
      // stay within support range of the nearest living MBT whenever a
      // contact is within 12 tiles. If beyond the leash, fall back toward
      // that MBT (mutual cover) instead of the objective/counter chase.
      // MBT itself and hurt retreats are exempt; no contacts = free race.
      if (!hurt && u.kind === "scout" && contacts.length) {
        const mbts = alive.filter(t => t.kind === "mbt");
        if (mbts.length) {
          const anchor = mbts.slice().sort((a, b) =>
            dist(u.x, u.y, a.x, a.y) - dist(u.x, u.y, b.x, b.y))[0];
          const leash = u.kind === "scout" ? 5 * FP : 8 * FP;
          const nearest = contacts.slice().sort((a, b) =>
            dist(u.x, u.y, a.x, a.y) - dist(u.x, u.y, b.x, b.y))[0];
          const nearestContact = dist(u.x, u.y, nearest.x, nearest.y);
          // Hill-presence exemption: a unit sitting on an objective we
          // hold/contest stays put (v9.1 leash pulled units off the hill
          // and regressed holder 2-0 -> 1-1).
          const onHill = obs.some(ob => dist(u.x, u.y, ob.x, ob.y) <= 3.5 * FP);
          if (!onHill && dist(u.x, u.y, anchor.x, anchor.y) > leash && nearestContact < 11 * FP) {
            // Shelter 3 tiles behind the MBT, away from the nearest hunter,
            // so the MBT hull screens the fragile unit.
            const dx = anchor.x - nearest.x, dy = anchor.y - nearest.y;
            const len = Math.hypot(dx, dy) || 1;
            goal = [anchor.x + (dx / len) * 3 * FP, anchor.y + (dy / len) * 3 * FP];
            goalField = null;
          }
        }
      }

      if (goal && o.canMove) {
        const fg = hurt ? null : fieldGoal(u, goalField);
        steerOrder(order, u, spec, fg || goal);
      }

      if (target) {
        if (gun.mode === "none") {
          if (spec.secondary && u.reload2 === 0 && targetDist <= spec.secondary.maxRange) order.fire = true;
        } else if (gun.mode === "direct") {
          const flight = gun.shellSpeed ? targetDist / gun.shellSpeed : 0;
          const lx = target.x + (target.vx || 0) * flight, ly = target.y + (target.vy || 0) * flight;
          order.aimAt = [lx, ly];
          const aimed = Math.abs(angDiff(u.turret, angleTo(u.x, u.y, lx, ly))) <= (gun.aimTolerance || 64);
          if (u.reload === 0 && aimed && targetDist <= gun.maxRange) order.fire = true;
        } else if (u.reload === 0 && targetDist >= (gun.minRange || 0) && targetDist <= (gun.maxRange || 0)) {
          const speed = Math.hypot(target.vx || 0, target.vy || 0);
          const nearHill = obs.some(ob => dist(target.x, target.y, ob.x, ob.y) <= 4 * FP);
          if (u.kind !== "artillery" || speed < 60 || nearHill) {
            const flight = gun.shellSpeed ? targetDist / gun.shellSpeed : 0;
            order.fire = [target.x + (target.vx || 0) * flight, target.y + (target.vy || 0) * flight];
          }
        }
      } else if (u.kind === "artillery" && gun.mode === "indirect" && u.reload === 0) {
        // No visible target: shell an enemy-held hill in range (denial).
        const hill = obs.find(ob => ob.owner !== side && ob.owner !== null &&
          dist(u.x, u.y, ob.x, ob.y) >= (gun.minRange || 0) &&
          dist(u.x, u.y, ob.x, ob.y) <= (gun.maxRange || 0));
        if (hill) order.fire = [hill.x, hill.y];
      }
      units.push(order);
    }
    return { units };
  },
};
