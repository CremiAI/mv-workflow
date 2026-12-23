// "Clay render" scene: a grid floor, columns + plain blocks so parallax shows when the camera moves, people =
// cylinders/blocks bouncing on the beat (or the choreography depth card standing in the middle of the scene — the
// "overlay" ref layout). The camera comes from cfg.frames (Python precomputes every frame: position, look-at point,
// fov, beat). The page never keeps its own time ⇒ frame i always renders the same image.
import * as THREE from "three";

let R, S, C, hud, g2, people = [], panel = null, cfg = null;
const FLOOR = 0xb9b4ac, BLOCK = 0xd8d3ca, PERSON = 0xe8925a;

function prop(geo, color, x, y, z) {
  const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: color, roughness: 0.95 }));
  m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; S.add(m); return m;
}

function makePerson(x, z) {             // body capsule + head sphere + 4 limb capsules, pivoting at the shoulders / hips
  const g = new THREE.Group(); g.position.set(x, 0, z); S.add(g);
  const mat = new THREE.MeshStandardMaterial({ color: PERSON, roughness: 0.8 });
  const add = (geo, px, py) => { const m = new THREE.Mesh(geo, mat); m.position.set(px, py, 0); m.castShadow = true; g.add(m); return m; };
  const body = add(new THREE.CapsuleGeometry(0.17, 0.5, 6, 12), 0, 1.15);
  const head = add(new THREE.SphereGeometry(0.12, 16, 12), 0, 1.62);
  const limb = (px, py, len) => {
    const k = new THREE.Group(); k.position.set(px, py, 0); g.add(k);
    const m = new THREE.Mesh(new THREE.CapsuleGeometry(0.055, len, 4, 8), mat); m.position.y = -len / 2 - 0.05; m.castShadow = true; k.add(m);
    return k;
  };
  return { g, body, head, armL: limb(-0.24, 1.38, 0.55), armR: limb(0.24, 1.38, 0.55), legL: limb(-0.1, 0.86, 0.72), legR: limb(0.1, 0.86, 0.72) };
}

function buildSet() {
  S.add(new THREE.HemisphereLight(0xffffff, 0x8a8478, 1.6));
  const d = new THREE.DirectionalLight(0xffffff, 2.2); d.position.set(4, 9, 6); d.castShadow = true;
  d.shadow.mapSize.set(1024, 1024); Object.assign(d.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8 }); S.add(d);
  const floor = prop(new THREE.PlaneGeometry(60, 60), FLOOR, 0, 0, 0); floor.rotation.x = -Math.PI / 2; floor.castShadow = false;
  const grid = new THREE.GridHelper(60, 60, 0x8c867c, 0xa29d94); grid.position.y = 0.002; S.add(grid);
  for (let i = 0; i < 10; i++) {          // ring of columns, radius 7 m: makes orbits / trucks easy to read
    const a = (i / 10) * Math.PI * 2;
    prop(new THREE.BoxGeometry(0.5, 4 + (i % 3), 0.5), BLOCK, Math.sin(a) * 7, (4 + (i % 3)) / 2, Math.cos(a) * 7);
  }
  [[3.2, -2.5, 0.8], [-3.5, 1.5, 0.6], [2.4, 3.4, 0.5], [-2.2, -3.8, 1.0]].forEach(([x, z, s]) =>
    prop(new THREE.BoxGeometry(s, s, s), BLOCK, x, s / 2, z));
  const wall = prop(new THREE.CylinderGeometry(12, 12, 6, 48, 1, true, Math.PI * 0.6, Math.PI * 0.8), 0xcfc9bf, 0, 3, 0);
  wall.material.side = THREE.BackSide;
}

function choreoPanel(n) {                  // choreography card standing in the middle of the scene, black background keyed ⇒ transparent
  // pose stick (n.stick): pure black background, keep the stick colours · depth: luma key (near = bright) — tends to catch the floor / nearby objects
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: { img: { value: null }, stick: { value: n.stick ? 1.0 : 0.0 } },
    vertexShader: "varying vec2 v; void main(){ v = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
    fragmentShader: "uniform sampler2D img; uniform float stick; varying vec2 v; void main(){ vec3 c = texture2D(img, v).rgb;" +
      " float l = max(c.r, max(c.g, c.b)); float a = stick > 0.5 ? smoothstep(0.06, 0.18, l) : smoothstep(0.30, 0.48, l);" +
      " gl_FragColor = vec4(stick > 0.5 ? c : vec3(0.15 + 0.85 * l), a); }",
  });
  const height = n.height_m || 2.4, width = height * (n.ratio || 16 / 9);
  const m = new THREE.Mesh(new THREE.PlaneGeometry(width, height), mat); m.position.set(0, height / 2, 0); S.add(m);
  return m;
}

window.init = async (c) => {
  cfg = c;
  R = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  R.setPixelRatio(1); R.setSize(c.w, c.h); R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFSoftShadowMap;
  R.setClearColor(0xcfc9bf);
  document.body.appendChild(R.domElement);
  S = new THREE.Scene(); S.fog = new THREE.Fog(0xcfc9bf, 14, 30);
  C = new THREE.PerspectiveCamera(40, c.w / c.h, 0.05, 100);
  buildSet();
  if (c.depth) panel = choreoPanel(c.depth);
  else for (let i = 0; i < Math.max(1, c.dancers); i++) {
    const k = i - (c.dancers - 1) / 2;    // formation: a row, the middle dancer in front
    people.push(makePerson(k * 0.9, -Math.abs(k) * 0.6));
  }
  hud = document.createElement("canvas"); hud.width = c.w; hud.height = c.h; g2 = hud.getContext("2d");
  return true;
};

function bounce(p, k, i) {                 // block dancer: bounces down on every beat, arms swing with the eight-count
  const x = Math.sin(Math.PI * k.phase), lr = (k.count + k.phase) * Math.PI / 2;
  p.g.position.y = -0.07 * x; p.body.rotation.z = 0.08 * Math.sin(lr + i);
  p.armL.rotation.z = -0.3 - 0.9 * Math.abs(Math.sin(lr)); p.armR.rotation.z = 0.3 + 0.9 * Math.abs(Math.cos(lr));
  p.armL.rotation.x = 0.6 * Math.sin(lr); p.armR.rotation.x = -0.6 * Math.sin(lr);
  p.legL.rotation.x = 0.25 * x; p.legR.rotation.x = -0.25 * x; p.head.position.y = 1.62 - 0.02 * x;
}

function drawHud(k) {
  const w = cfg.w, h = cfg.h, s = h / 720;
  g2.font = `bold ${Math.round(26 * s)}px Helvetica, Arial, sans-serif`; g2.fillStyle = "rgba(0,0,0,.55)";
  g2.fillRect(0, 0, w, 44 * s); g2.fillStyle = "#fff";
  g2.fillText(`BLOCK ${cfg.block} · SHOT ${k.shot}/${cfg.n_shots} · ${cfg.labels[k.shot - 1]}`, 16 * s, 31 * s);
  const o = 44 * s, x0 = w - 8 * (o + 6 * s) - 10 * s, y0 = h - o - 14 * s;
  for (let d = 1; d <= 8; d++) {
    g2.fillStyle = d === k.count ? (k.on_beat ? "#ffcc00" : "#e8925a") : "rgba(0,0,0,.5)";
    g2.fillRect(x0 + (d - 1) * (o + 6 * s), y0, o, o); g2.fillStyle = "#fff";
    g2.fillText(String(d), x0 + (d - 1) * (o + 6 * s) + 14 * s, y0 + 31 * s);
  }
  g2.fillText(`phrase ${k.phrase}`, x0 - 140 * s, y0 + 31 * s);
  if (k.on_beat && k.count === 1) { g2.strokeStyle = "#ffcc00"; g2.lineWidth = 10 * s; g2.strokeRect(5 * s, 5 * s, w - 10 * s, h - 10 * s); }
}

const loadTexture = (url) => new Promise((resolve, reject) => new THREE.TextureLoader().load(url, resolve, undefined, reject));

window.draw = async (i) => {
  const k = cfg.frames[i];
  C.position.set(...k.p); C.fov = k.f; C.updateProjectionMatrix(); C.lookAt(...k.t);
  if (panel) {
    const t = await loadTexture(`${cfg.depth.url}/${String(i + 1).padStart(5, "0")}.jpg`);
    if (panel.material.uniforms.img.value) panel.material.uniforms.img.value.dispose();
    panel.material.uniforms.img.value = t;
    panel.rotation.y = Math.atan2(k.p[0], k.p[2]);   // always faces the camera (vertical-axis billboard)
  } else people.forEach((p, j) => bounce(p, k, j));
  R.render(S, C);
  g2.drawImage(R.domElement, 0, 0);
  if (cfg.hud) drawHud(k);
  return hud.toDataURL("image/jpeg", 0.92);
};
