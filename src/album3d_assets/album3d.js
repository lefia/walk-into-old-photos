"use strict";
// Paper and desk textures are drawn once into small PNGs (cheaper to paint during 3D page turns than the
// SVG feTurbulence fallbacks in album3d.css, which stay in place if this fails).
(function bakeTextures() {
  try {
    const tile = (w, h, px) => {
      const c = document.createElement("canvas"); c.width = w; c.height = h;
      const g = c.getContext("2d"), im = g.createImageData(w, h);
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) px(im.data, 4 * (y * w + x), x, y);
      g.putImageData(im, 0, 0);
      return `url(${c.toDataURL("image/png")})`;
    };
    const root = document.documentElement.style;
    root.setProperty("--noise", tile(160, 160, (d, i) => {
      d[i] = 107; d[i + 1] = 89; d[i + 2] = 56; d[i + 3] = Math.random() * 30;
    }));
    const rows = Array.from({ length: 256 }, () => Math.random());
    root.setProperty("--grain", tile(256, 256, (d, i, x, y) => {
      const r = 0.65 * rows[y] + 0.35 * Math.random();
      d[i] = 140; d[i + 1] = 107; d[i + 2] = 77; d[i + 3] = r * 48;
    }));
  } catch (e) { /* keep the CSS textures */ }
})();
// 3D reminiscence album: front page grid + photo pages (#/photo/<id>). Still photo first; 「走進照片」
// lazy-loads scenes/<id>.js (base64 layers, no fetch, so it works from file://) and renders a live 2.5D
// view with WebGL 2. Renderer = WebGL v2 prototype: back-projected background mesh (stretched at depth
// breaks), person layer as a textured plane at the M6 person depth, i.e. a plane homography of
// restored.png pixels.

const ALBUM = window.ALBUM3D || [];
const $ = id => document.getElementById(id);

function element(tag, { className = "", text } = {}) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}
function link(label, url) {
  const node = element("a", { text: label });
  if (/^https?:\/\//i.test(url)) { node.href = url; node.target = "_blank"; node.rel = "noopener"; }
  return node;
}

// ------------------------------------------------------------------ WebGL renderer
function createRenderer(canvas) {
  const gl = canvas.getContext("webgl2", { antialias: true, premultipliedAlpha: false, preserveDrawingBuffer: true });
  if (!gl) return null;
  const VS = `#version 300 es
  in vec3 aPos; in vec2 aUV;
  uniform mat3 uR; uniform vec3 uT; uniform vec4 uK; uniform vec2 uSize;
  out vec2 vUV;
  const float N = 0.05, F = 500.0;
  void main() {
    vec3 c = uR * aPos + uT;                       // X_c = R X + t
    float u = uK.x * c.x + uK.z * c.z;             // (fx X + cx Z) = u Z
    float v = uK.y * c.y + uK.w * c.z;
    // OpenCV pixel centre u sits at GL window coordinate u + 0.5.
    gl_Position = vec4(2.0 * (u + 0.5 * c.z) / uSize.x - c.z, c.z - 2.0 * (v + 0.5 * c.z) / uSize.y,
                       (F + N) / (F - N) * c.z - 2.0 * F * N / (F - N), c.z);
    vUV = aUV;
  }`;
  const FS = `#version 300 es
  precision highp float;
  in vec2 vUV; uniform sampler2D uTex; out vec4 o;
  void main() { o = texture(uTex, vUV); }`;
  const compile = (type, src) => {
    const s = gl.createShader(type);
    gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  };
  const prog = gl.createProgram();
  gl.attachShader(prog, compile(gl.VERTEX_SHADER, VS));
  gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, FS));
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
  gl.useProgram(prog);
  const loc = n => gl.getUniformLocation(prog, n);
  const U = { R: loc("uR"), T: loc("uT"), K: loc("uK"), size: loc("uSize"), tex: loc("uTex") };
  const aPos = gl.getAttribLocation(prog, "aPos"), aUV = gl.getAttribLocation(prog, "aUV");

  const loadImage = src => { const im = new Image(); im.src = src; return im.decode().then(() => im); };
  function texture(img) {
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return t;
  }
  function mesh(pos, uv, idx) {
    const vao = gl.createVertexArray();
    gl.bindVertexArray(vao);
    const bufs = [gl.createBuffer(), gl.createBuffer(), gl.createBuffer()];
    gl.bindBuffer(gl.ARRAY_BUFFER, bufs[0]); gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(aPos); gl.vertexAttribPointer(aPos, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, bufs[1]); gl.bufferData(gl.ARRAY_BUFFER, uv, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(aUV); gl.vertexAttribPointer(aUV, 2, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, bufs[2]); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idx, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    return { vao, bufs, count: idx.length };
  }
  function planeQuad(K, z, u0, v0, u1, v1) {
    const X = u => (u - K.cx) / K.fx * z, Y = v => (v - K.cy) / K.fy * z;
    return mesh(new Float32Array([X(u0), Y(v0), z, X(u1), Y(v0), z, X(u0), Y(v1), z, X(u1), Y(v1), z]),
                new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), new Uint32Array([0, 2, 1, 1, 2, 3]));
  }

  async function build(S) {
    const m = S.meta, K = m.K, W = m.width, H = m.height;
    const [bgImg, dImg, pImg] = await Promise.all([loadImage(S.bg), loadImage(S.depth),
                                                   S.person ? loadImage(S.person) : null]);
    const c2 = document.createElement("canvas"); c2.width = W; c2.height = H;
    const g2 = c2.getContext("2d", { willReadFrequently: true });
    g2.drawImage(dImg, 0, 0);
    const px = g2.getImageData(0, 0, W, H).data;
    const { near_m: near, far_m: far } = m.depth_packing;
    const s = m.mesh_stride, us = [], vs = [];
    for (let u = 0; u < W; u += s) us.push(u); if (us[us.length - 1] !== W - 1) us.push(W - 1);
    for (let v = 0; v < H; v += s) vs.push(v); if (vs[vs.length - 1] !== H - 1) vs.push(H - 1);
    const nu = us.length, nv = vs.length;
    const pos = new Float32Array(nu * nv * 3), uv = new Float32Array(nu * nv * 2);
    let k = 0;
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++, k++) {
      const u = us[i], v = vs[j], p = 4 * (v * W + u);
      const z = 1 / (1 / far + ((px[p] * 256 + px[p + 1]) / 65535) * (1 / near - 1 / far));
      pos[3 * k] = (u - K.cx) / K.fx * z; pos[3 * k + 1] = (v - K.cy) / K.fy * z; pos[3 * k + 2] = z;
      uv[2 * k] = (u + 0.5) / W; uv[2 * k + 1] = (v + 0.5) / H;
    }
    const idx = new Uint32Array((nu - 1) * (nv - 1) * 6);
    let n = 0;
    for (let j = 0; j < nv - 1; j++) for (let i = 0; i < nu - 1; i++) {
      const a = j * nu + i, b = a + 1, c = a + nu, d = c + 1;
      idx[n++] = a; idx[n++] = c; idx[n++] = b; idx[n++] = b; idx[n++] = c; idx[n++] = d;
    }
    const sc = { meta: m, bgTex: texture(bgImg), bgMesh: mesh(pos, uv, idx), person: null };
    if (pImg && m.person_bbox) {
      const b = m.person_bbox;
      sc.person = { quad: planeQuad(K, m.person_depth_m, b.x0 - 0.5, b.y0 - 0.5, b.x1 - 0.5, b.y1 - 0.5),
                    tex: texture(pImg) };
    }
    return sc;
  }
  function dispose(sc) {
    if (!sc) return;
    for (const m of [sc.bgMesh, sc.person && sc.person.quad]) if (m) {
      gl.deleteVertexArray(m.vao); m.bufs.forEach(b => gl.deleteBuffer(b));
    }
    gl.deleteTexture(sc.bgTex);
    if (sc.person) gl.deleteTexture(sc.person.tex);
  }

  const rotY = a => [Math.cos(a), 0, Math.sin(a), 0, 1, 0, -Math.sin(a), 0, Math.cos(a)];
  const rotX = a => [1, 0, 0, 0, Math.cos(a), -Math.sin(a), 0, Math.sin(a), Math.cos(a)];
  const mul = (A, B) => { const C = new Array(9).fill(0);
    for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) for (let i = 0; i < 3; i++) C[3 * r + c] += A[3 * r + i] * B[3 * i + c];
    return C; };
  // Pose for normalised view (ux, uy) in [-1, 1]^2: orbit about the person point P = (0, 0, d).
  function pose(m, range, ux, uy) {
    const d = m.person_depth_m, A = range * m.max_translation_ratio * d, amax = range * m.max_angle_rad;
    const R = mul(rotY(0.5 * amax * ux), rotX(-0.5 * 0.6 * amax * uy));
    const t = [-R[2] * d - A * ux, -R[5] * d - 0.6 * A * uy, d - R[8] * d];   // (I - R) P + t0
    return { R, t };
  }
  function render(sc, range, ux, uy) {
    const m = sc.meta, z = m.zoom_factor, { R, t } = pose(m, range, ux, uy);
    if (canvas.width !== m.width || canvas.height !== m.height) { canvas.width = m.width; canvas.height = m.height; }
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0.14, 0.17, 0.16, 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.uniformMatrix3fv(U.R, true, new Float32Array(R));
    gl.uniform3fv(U.T, t);
    gl.uniform4f(U.K, m.K.fx * z, m.K.fy * z, m.K.cx, m.K.cy);
    gl.uniform2f(U.size, m.width, m.height);
    gl.activeTexture(gl.TEXTURE0); gl.uniform1i(U.tex, 0);
    gl.disable(gl.BLEND); gl.enable(gl.DEPTH_TEST);
    gl.bindTexture(gl.TEXTURE_2D, sc.bgTex);
    gl.bindVertexArray(sc.bgMesh.vao);
    gl.drawElements(gl.TRIANGLES, sc.bgMesh.count, gl.UNSIGNED_INT, 0);
    if (sc.person) {                     // person always over the background, as in M6's composite
      gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND);
      gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      gl.bindTexture(gl.TEXTURE_2D, sc.person.tex);
      gl.bindVertexArray(sc.person.quad.vao);
      gl.drawElements(gl.TRIANGLES, sc.person.quad.count, gl.UNSIGNED_INT, 0);
    }
    gl.bindVertexArray(null);
  }
  return { build, dispose, render };
}

// ------------------------------------------------------------------ lazy scene loading (script tags work on file://)
const sceneScripts = {};
function loadSceneData(photo) {
  const store = window.ALBUM3D_SCENES || {};
  if (store[photo.id]) return Promise.resolve(store[photo.id]);
  if (!sceneScripts[photo.id]) {
    sceneScripts[photo.id] = new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = photo.scene;
      s.onload = () => (window.ALBUM3D_SCENES || {})[photo.id] ? resolve(window.ALBUM3D_SCENES[photo.id]) : reject(new Error("empty"));
      s.onerror = () => { delete sceneScripts[photo.id]; reject(new Error("load")); };
      document.head.append(s);
    });
  }
  return sceneScripts[photo.id];
}


// ------------------------------------------------------------------ pages
const front = $("front"), page = $("photo"), stage = $("stage"), still = $("still"), canvas = $("view");
const hint = $("hint"), loading = $("loading"), status = $("status");
const walkIn = $("walk-in"), walkOut = $("walk-out"), rangeControl = $("range-control");
const rangeInput = $("range"), rangeValue = $("range-value"), aiNote = $("ai-note");
const rangeToggle = $("range-toggle"), rangePanel = $("range-panel");
const cover = $("cover"), coverBoard = $("cover-board");
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const narrow = () => window.matchMedia("(max-width: 43.75rem)").matches;
// Recording hook: the walkthrough script slows CSS animations (CDP) and sets this to match.
let animSpeed = 1;

let renderer = null, scene = null, current = -1, walking = false, range = 0.5, token = 0, flipping = false;
const pointer = { x: 0, y: 0 }, view = { x: 0, y: 0 };
let lastInput = -1e9;

// Four black photo corners (decoration only, hidden from screen readers).
function corners() {
  return ["tl", "tr", "bl", "br"].map(c => {
    const s = element("span", { className: `corner ${c}` });
    s.setAttribute("aria-hidden", "true");
    return s;
  });
}
const rangeWords = r => (r < 0.4 ? "輕微" : r < 0.65 ? "適中" : "明顯");
function showRange() { rangeValue.textContent = rangeWords(range); }

function buildGrid() {
  const grid = $("grid");
  ALBUM.forEach((p, i) => {
    const li = element("li", { className: "photo-card" });
    li.style.setProperty("--i", String(i));
    const a = element("a");
    a.href = `#/photo/${encodeURIComponent(p.id)}`;
    const img = element("img");
    img.src = p.still; img.alt = "";
    const print = element("span", { className: "print" });
    print.append(img, ...corners());
    const label = element("span", { className: "label" });
    label.append(element("span", { className: "place", text: p.place || "地點未記載" }),
                 element("span", { className: "year", text: String(p.year) }));
    a.setAttribute("aria-label", `${p.place || "地點未記載"}，${p.year}`);
    a.append(print, label);
    li.append(a);
    grid.append(li);
  });
}

// ------------------------------------------------------------------ page flip
// Before the DOM changes we keep copies of the visible spread's two pages; after it changes, a "leaf"
// carrying old page (front) / new page (back) turns over the spine, above an underlay of the old page
// it will land on. Pure CSS 3D; the WebGL loop is idle meanwhile (3D mode is left before any page turn).
function visibleView() { return front.hidden ? page : front; }
function snapshot(v) {
  const pages = v.querySelectorAll(":scope > .book > .page");
  const aspect = getComputedStyle(v).getPropertyValue("--aspect");
  return [...pages].map(p => {
    const c = p.cloneNode(true);
    if (aspect) c.style.setProperty("--aspect", aspect);   // keep the old photo's shape on the turning page
    c.removeAttribute("id");
    c.querySelectorAll("[id]").forEach(n => n.removeAttribute("id"));
    c.querySelectorAll("canvas").forEach(n => n.remove());
    return c;
  });
}
function flip(oldPages, dir) {
  const v = visibleView(), book = v.querySelector(".book");
  const side = dir > 0 ? "next" : "prev";
  if (reduceMotion || narrow() || !oldPages || oldPages.length !== 2) {
    v.classList.remove("fade-in", "slide-next", "slide-prev"); void v.offsetWidth;
    v.classList.add(reduceMotion || !oldPages ? "fade-in" : `slide-${side}`);
    return;
  }
  const newPages = snapshot(v);
  // Turning forward lifts the old right page and lays the new left page down; backward the mirror image.
  const lifted = dir > 0 ? oldPages[1] : oldPages[0];
  const landing = dir > 0 ? newPages[0] : newPages[1];
  const face = (pg, back, half2) => {
    const f = element("div", { className: `leaf-face ${back ? "leaf-back" : "leaf-front"}${half2 ? " half-2" : ""}` });
    f.append(pg);
    return f;
  };
  // Inner strip (next to the spine) and outer strip; which half of each page they carry, in strip order.
  const inner = element("div", { className: "strip inner" }), outer = element("div", { className: "strip outer" });
  if (dir > 0) {
    inner.append(face(lifted.cloneNode(true), false, false), face(landing.cloneNode(true), true, true));
    outer.append(face(lifted, false, true), face(landing, true, false));
  } else {
    inner.append(face(lifted.cloneNode(true), false, true), face(landing.cloneNode(true), true, false));
    outer.append(face(lifted, false, false), face(landing, true, true));
  }
  const leaf = element("div", { className: `leaf ${side}` });
  leaf.append(inner, outer);
  const under = element("div", { className: `flip-under ${side}` });
  under.append(dir > 0 ? oldPages[0] : oldPages[1]);
  const reveal = element("div", { className: `flip-cast ${side}-reveal` });
  const land = element("div", { className: `flip-cast ${side}-land` });
  const parts = [under, reveal, leaf, land];
  for (const n of parts) n.setAttribute("aria-hidden", "true");
  book.append(...parts);
  flipping = true;
  const done = () => { parts.forEach(n => n.remove()); flipping = false; };
  leaf.addEventListener("animationend", e => { if (e.target === leaf) done(); });
  setTimeout(done, 1400 / animSpeed);   // safety net
}

// ------------------------------------------------------------------ views
function showPhoto(index) {
  leave3D(false);
  current = index;
  const p = ALBUM[index];
  front.hidden = true; page.hidden = false;
  page.style.setProperty("--aspect", String(p.aspect || 1.5));
  still.src = p.still; still.alt = `${p.place || ""} ${p.year} 的老照片`;
  $("photo-place").replaceChildren(p.place || "地點未記載", element("span", { className: "year", text: String(p.year) }));
  $("photo-title").textContent = p.title;
  $("caption").hidden = !p.caption; $("caption").textContent = p.caption || "";
  const credit = $("credit");
  credit.replaceChildren(`${p.author} · ${p.license} · `);
  if (p.holding) credit.append(link(p.holding.name, p.holding.url), " · ");
  credit.append(link("照片來源", p.url));
  const qs = $("questions"); qs.replaceChildren(...p.questions.map(q => element("li", { text: q })));
  document.querySelectorAll(".counter").forEach(c => { c.textContent = `第 ${index + 1} / ${ALBUM.length} 張`; });
  page.querySelector(".folio-left").textContent = String(2 * index + 3);
  page.querySelector(".folio-right").textContent = String(2 * index + 4);
  range = p.range; rangeInput.value = String(range); showRange();
  document.title = `${p.place || p.title}｜走進老照片`;
  if (ALBUM[index + 1]) { const im = new Image(); im.src = ALBUM[index + 1].still; }
}

function showFront() {
  leave3D(false);
  current = -1;
  page.hidden = true; front.hidden = false;
  document.title = "走進老照片｜回憶相簿";
}

async function enter3D() {
  const p = ALBUM[current], my = ++token;
  status.textContent = "";
  if (!renderer) {
    try { renderer = createRenderer(canvas); } catch (e) { renderer = null; }
    if (!renderer) { status.textContent = "這個瀏覽器無法顯示立體視角，請改用最新版 Edge 或 Chrome。"; return; }
  }
  walkIn.disabled = true; loading.hidden = false;
  try {
    const data = await loadSceneData(p);
    const sc = await renderer.build(data);
    if (my !== token) { renderer.dispose(sc); return; }
    renderer.dispose(scene); scene = sc;
  } catch (e) {
    if (my === token) { status.textContent = "這張照片的立體資料無法載入，先看原照片。"; walkIn.disabled = false; loading.hidden = true; }
    return;
  }
  walking = true; loading.hidden = true;
  view.x = view.y = pointer.x = pointer.y = 0; lastInput = performance.now();
  renderer.render(scene, range, 0, 0);
  // The still stays underneath while the canvas fades in (no dark flash); the opaque canvas then covers it.
  canvas.hidden = false; canvas.style.opacity = 0;
  requestAnimationFrame(() => { canvas.style.opacity = 1; });
  still.setAttribute("aria-hidden", "true");
  stage.classList.add("walking"); stage.tabIndex = 0;
  walkIn.hidden = true; walkIn.disabled = false; walkOut.hidden = false;
  rangeControl.hidden = false; aiNote.hidden = false; hint.hidden = false; hint.style.opacity = 1;
  walkOut.focus();
  window.__album.ready = true;
}

function leave3D(focus = true) {
  token++;
  walking = false;
  canvas.hidden = true; still.removeAttribute("aria-hidden"); loading.hidden = true;
  stage.classList.remove("walking"); stage.removeAttribute("tabindex");
  walkIn.hidden = false; walkIn.disabled = false; walkOut.hidden = true;
  rangeControl.hidden = true; setRangePanel(false); aiNote.hidden = true; hint.hidden = true;
  status.textContent = "";
  if (window.__album) window.__album.ready = false;
  if (focus) walkIn.focus();
}

function point(clientX, clientY) {
  const r = stage.getBoundingClientRect();
  pointer.x = Math.max(-1, Math.min(1, ((clientX - r.left) / r.width) * 2 - 1));
  pointer.y = Math.max(-1, Math.min(1, ((clientY - r.top) / r.height) * 2 - 1));
  lastInput = performance.now();
  hint.style.opacity = 0;
}

let routed = false;
function route() {
  const m = location.hash.match(/^#\/photo\/(.+)$/);
  const i = m ? ALBUM.findIndex(p => p.id === decodeURIComponent(m[1])) : -1;
  if (i === current && (i >= 0 || !front.hidden)) { routed = true; return; }
  const dir = i < 0 ? -1 : current < 0 ? 1 : Math.sign(i - current) || 1;
  const old = snapshot(visibleView());
  if (i >= 0) showPhoto(i); else showFront();
  window.scrollTo(0, 0);
  if (routed) flip(old, dir);
  routed = true;
}
const go = i => { location.hash = `#/photo/${encodeURIComponent(ALBUM[(i + ALBUM.length) % ALBUM.length].id)}`; };

function tick(now) {
  if (walking && scene && !flipping && !window.__album.paused) {
    let tx = pointer.x, ty = pointer.y;
    if (now - lastInput > 3000) {                    // gentle idle sway when nobody is moving
      if (!reduceMotion) { const t = now / 1000; tx = 0.6 * Math.sin(t * 0.5); ty = 0.3 * Math.sin(t * 0.33); }
      hint.style.opacity = 1;
    }
    view.x += (tx - view.x) * 0.12; view.y += (ty - view.y) * 0.12;
    renderer.render(scene, range, view.x, view.y);
    frames++;
  }
  if (now - fpsT >= 1000) { window.__album.fps = frames * 1000 / (now - fpsT); frames = 0; fpsT = now; }
  requestAnimationFrame(tick);
}
let frames = 0, fpsT = performance.now();

// Hooks for automated checks (screenshots, person-region diff).
window.__album = {
  fps: 0, ready: false, paused: false,
  open: id => { location.hash = `#/photo/${encodeURIComponent(id)}`; },
  enter3D, leave3D,
  render(ux, uy) { if (scene) renderer.render(scene, range, ux, uy); },
  setRange(r) { range = r; }, get range() { return range; },
  get flipping() { return flipping; },
  set animSpeed(v) { animSpeed = v; },
};

// ------------------------------------------------------------------ controls
walkIn.addEventListener("click", enter3D);
walkOut.addEventListener("click", () => leave3D());
document.querySelectorAll("[data-step]").forEach(b =>
  b.addEventListener("click", () => go(current + Number(b.dataset.step))));
function setRangePanel(open) {
  rangePanel.hidden = !open;
  rangeToggle.setAttribute("aria-expanded", String(open));
}
rangeToggle.addEventListener("click", () => setRangePanel(rangePanel.hidden));
rangeInput.addEventListener("input", () => { range = Number(rangeInput.value); showRange(); });
document.addEventListener("pointerdown", e => {
  if (!rangePanel.hidden && !rangeControl.contains(e.target)) setRangePanel(false);
});
stage.addEventListener("pointermove", e => { if (walking) point(e.clientX, e.clientY); });
stage.addEventListener("pointerdown", e => { if (walking) { stage.setPointerCapture(e.pointerId); point(e.clientX, e.clientY); } });
stage.addEventListener("pointerleave", () => { pointer.x = pointer.y = 0; });
stage.addEventListener("keydown", e => {
  if (!walking) return;
  const step = 0.25, keys = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
  if (keys[e.key]) {
    e.preventDefault(); e.stopPropagation();
    pointer.x = Math.max(-1, Math.min(1, pointer.x + keys[e.key][0]));
    pointer.y = Math.max(-1, Math.min(1, pointer.y + keys[e.key][1]));
    lastInput = performance.now(); hint.style.opacity = 0;
  } else if (e.key === "Home") { pointer.x = pointer.y = 0; lastInput = performance.now(); }
});
document.addEventListener("keydown", e => {
  if (!cover.hidden || e.target.matches("input, textarea, select")) return;
  if (current < 0) return;
  if (e.key === "Escape" && walking) leave3D();
  else if (e.key === "PageDown" || (e.key === "ArrowRight" && !walking)) go(current + 1);
  else if (e.key === "PageUp" || (e.key === "ArrowLeft" && !walking)) go(current - 1);
});
// Swipe left/right on the pages to turn them (not on the photo while it is in 3D mode).
let swipe = null;
page.addEventListener("touchstart", e => {
  if (walking && stage.contains(e.target)) { swipe = null; return; }
  swipe = { x: e.touches[0].clientX, y: e.touches[0].clientY };
}, { passive: true });
page.addEventListener("touchend", e => {
  if (!swipe) return;
  const dx = e.changedTouches[0].clientX - swipe.x, dy = e.changedTouches[0].clientY - swipe.y;
  swipe = null;
  if (Math.abs(dx) > 70 && Math.abs(dx) > 1.5 * Math.abs(dy)) go(current + (dx < 0 ? 1 : -1));
}, { passive: true });
window.addEventListener("hashchange", route);

// ------------------------------------------------------------------ cover: hinges open on the left spine
let coverSeen = false;
try { coverSeen = !!sessionStorage.getItem("album3d-cover-opened"); } catch (e) { /* storage blocked */ }

function placeCover() {
  // Closed: the cover lies exactly over the right page of the contents spread (plus the hardcover rim);
  // on narrow screens it fills the viewport.
  if (narrow()) {
    Object.assign(coverBoard.style, { left: "4vw", top: "4vh", width: "92vw", height: "92vh" });
    return;
  }
  const r = front.querySelector(".page.right").getBoundingClientRect();
  coverBoard.style.setProperty("--dx", `${front.querySelector(".book").getBoundingClientRect().width / 4}px`);
  Object.assign(coverBoard.style, { left: `${r.left}px`, top: `${r.top - 11}px`,
                                    width: `${r.width + 13}px`, height: `${Math.min(r.height + 25, innerHeight - r.top + 11)}px` });
}
function finishCover() {
  cover.hidden = true;
  cover.classList.remove("opening", "landed");
  document.body.classList.remove("closed", "opening-book", "cover-shown");
  if (openedByKey) $("grid").querySelector("a")?.focus({ preventScroll: true });
}
let openedByKey = false;
function openCover(e) {
  if (cover.hidden || cover.classList.contains("opening")) return;
  openedByKey = !!e && (e.type === "keydown" || e.detail === 0);
  try { sessionStorage.setItem("album3d-cover-opened", "1"); } catch (e) { /* file:// may block */ }
  if (reduceMotion) { finishCover(); return; }
  cover.classList.add("opening");
  document.body.classList.add("opening-book");
  // Half-way the board passes the spine: the real left page fades in under the inside-cover paper.
  setTimeout(() => { cover.classList.add("landed"); }, 1250 / animSpeed);
  setTimeout(finishCover, 1700 / animSpeed);
}
if (!location.hash.startsWith("#/photo/") && !coverSeen) {
  document.body.classList.add("closed", "cover-shown");
  cover.hidden = false;
  requestAnimationFrame(placeCover);
  window.addEventListener("resize", () => { if (!cover.hidden) placeCover(); });
  $("cover-open").focus({ preventScroll: true });
} else {
  document.body.classList.add("reveal");
}
cover.addEventListener("click", openCover);
cover.addEventListener("wheel", openCover, { passive: true });
cover.addEventListener("touchmove", openCover, { passive: true });
document.addEventListener("keydown", e => {
  if (!cover.hidden && ["ArrowDown", "ArrowRight", "PageDown", " ", "Enter"].includes(e.key)) { e.preventDefault(); openCover(e); }
});

buildGrid();
route();
requestAnimationFrame(tick);
