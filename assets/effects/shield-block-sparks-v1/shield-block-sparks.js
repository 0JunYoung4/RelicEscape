// Original RelicEscape shield contact effect, rendered with patch-gg/pixelfx (MIT).
// The hit-spark catalog recipe was inspected for timing; this drawing is original.
import { Rng, fit } from "../../core/index.js";

export const meta = {
  name: "RelicEscape shield block sparks",
  desc: "A brief ivory shield contact flicks seven amber shards right, then three tiny embers fall away. No smoke or blast.",
  tags: ["impact", "shield", "block", "metal", "spark", "directional", "one-shot"],
  size: [96, 72],
  origin: [18, 36],
  duration: .2,
  loop: false,
  fps: 60,
  bg: "dark",
  options: {
    palette: ["#654223", "#a1692c", "#d89a3d", "#f5c45e", "#ffe5a1", "#fff4d5", "#fffdf0"],
    seed: 37,
  },
};

export function draw(p, t, o) {
  if (t >= meta.duration) return;
  const C = fit(o.palette, 7), R = new Rng(o.seed);
  // Seven separate paths fan to the right instead of forming a fireball.
  for (let i = 0; i < 7; i++) {
    const a = -.92 + i * .215 + R.range(-.035, .035);
    const v = R.range(225, 340), life = R.range(.125, .18), delay = i > 4 ? .009 : 0;
    const age = t - delay;
    if (age < 0 || age >= life) continue;
    const drag = 2.6, travel = (1 - Math.exp(-drag * age)) / drag;
    const x = 1 + Math.cos(a) * v * travel;
    const y = Math.sin(a) * v * travel + 370 * age * age;
    const fade = Math.min(1, (life - age) / .035);
    const vx = Math.cos(a) * v * Math.exp(-drag * age);
    const vy = Math.sin(a) * v * Math.exp(-drag * age) + 740 * age;
    const length = (4.8 + (i % 3) * 1.6) * (1 - age / life * .68);
    const speed = Math.hypot(vx, vy), dx = vx / speed, dy = vy / speed;
    const tail = age < .07 ? C[3] : C[2];
    p.line(x - dx * length, y - dy * length, x, y, tail, fade);
    p.line(x - dx * length * .36, y - dy * length * .36, x, y,
           age < .055 ? C[5] : C[4], fade);
    if (age < .08) p.px(x, y, C[6]);
    p.glow(x, y, 2.6, C[3], .085 * fade);
  }
  // A few separate heavy flecks drop below the contact after the main fan opens.
  for (let i = 0; i < 3; i++) {
    const delay = .026 + i * .009, age = t - delay;
    const vx = 44 + R.range(0, 35), vy = 20 + R.range(0, 28), life = .13 - i * .012;
    if (age < 0 || age >= life) continue;
    const x = 2 + vx * age, y = vy * age + 550 * age * age;
    p.line(x - 1, y - 1, x, y, C[2], Math.min(1, (life - age) / .025));
    p.px(x, y, age < .055 ? C[4] : C[3]);
  }
  // A small 1–2 frame ivory clink, with a narrow upright edge on the shield.
  if (t < .034) {
    const k = t < .017 ? 1 : .62;
    p.line(-2, -10 * k, 1, 10 * k, C[4]);
    p.line(-4, 5 * k, 10 * k, -5 * k, C[5]);
    p.poly([[0, -5 * k], [4 * k, 0], [0, 4 * k], [-3 * k, 0]], C[6]);
    p.line(1, -6 * k, 2, 6 * k, C[6]);
    p.glow(0, 0, 10, C[3], .18 * k);
  }
}
