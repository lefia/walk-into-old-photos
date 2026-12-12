"use strict";
// Paper and desk textures are drawn once into small PNGs (cheaper to paint during 3D page turns than the
// SVG feTurbulence fallbacks in album3d.css, which stay in place if this fails).
(function bakeTextures() {
  try {
    const tile = (w, h, px, opaque) => {
      const c = document.createElement("canvas"); c.width = w; c.height = h;
      const g = c.getContext("2d"), im = g.createImageData(w, h);
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) px(im.data, 4 * (y * w + x), x, y);
      g.putImageData(im, 0, 0);
      return `url(${c.toDataURL(opaque ? "image/jpeg" : "image/png", 0.88)})`;
    };
    const root = document.documentElement.style;
    root.setProperty("--noise", tile(160, 160, (d, i) => {
      d[i] = 107; d[i + 1] = 89; d[i + 2] = 56; d[i + 3] = Math.random() * 30;
    }));
    // Walnut desk top: four planks, each with its own tone and grain; tiles in both directions.
    const TW = 768, TH = 512, PLANK = 128, TAU = 2 * Math.PI;
    const streak = Array.from({ length: TH }, () => Math.random());
    const plank = Array.from({ length: TH / PLANK }, () => ({
      tone: 0.86 + 0.22 * Math.random(), joint: Math.floor(Math.random() * TW),
      a: TAU * Math.random(), b: TAU * Math.random(), c: 0.18 + 0.1 * Math.random() }));
    root.setProperty("--wood", tile(TW, TH, (d, i, x, y) => {
      const k = Math.floor(y / PLANK), p = plank[k], yy = y - k * PLANK;
      const wave = 9 * Math.sin(TAU * x / TW + p.a) + 4 * Math.sin(2 * TAU * x / TW + p.b);
      const ring = 0.5 + 0.5 * Math.sin((yy + wave) * p.c + 2.2 * Math.sin(yy * 0.06 + p.a));
      const fine = streak[k * PLANK + ((Math.floor(yy + wave / 3) % PLANK) + PLANK) % PLANK];
      let v = p.tone * (0.78 + 0.2 * ring + 0.16 * fine + 0.05 * Math.random());
      if (yy < 2 || Math.abs(x - p.joint) < 1) v *= 0.45; else if (yy === 2) v *= 1.18;
      d[i] = 92 * v; d[i + 1] = 58 * v; d[i + 2] = 34 * v; d[i + 3] = 255;
    }, true));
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

// ------------------------------------------------------------------ language (T-23)
// UI strings come from i18n.js (window.ALBUM_I18N); photo content from data.js: Traditional Chinese at the top
// level of each record, English under "en". Order: ?lang=, then the saved choice, then Traditional Chinese.
// The URL is never rewritten (history state calls can throw on file://), nor the hash (the router's).
const I18N = window.ALBUM_I18N || {};
const LANG_KEY = "album3d-lang";
function normLang(value) {
  const v = String(value || "").toLowerCase();
  if (v === "zh" || v === "zh-hant" || v.startsWith("zh-hant-")) return "zh-Hant";
  if (v === "en" || v.startsWith("en-")) return "en";
  return null;
}
function initialLang() {
  let asked = null, saved = null;
  try { asked = new URLSearchParams(location.search).get("lang"); } catch (e) { /* no query */ }
  try { saved = localStorage.getItem(LANG_KEY); } catch (e) { /* storage blocked on file:// */ }
  const pick = normLang(asked) || normLang(saved);
  return pick && I18N[pick] ? pick : "zh-Hant";
}
let lang = initialLang();
const lookup = (dict, key) => key.split(".").reduce((o, k) => (o == null ? undefined : o[k]), dict);
function t(key, vars = {}) {
  let s = lookup(I18N[lang], key);
  if (typeof s !== "string") s = lookup(I18N["zh-Hant"], key);
  if (typeof s !== "string") return key;
  return s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
}
// Photo content in the active language. An English field that is missing falls back to the Chinese one,
// marked zh so it is tagged lang="zh-Hant" (never shown as "Place not recorded" when a place exists).
function content(p) {
  const en = lang === "en" ? (p.en || {}) : null;
  const pick = (enValue, zhValue) => (!en ? { value: zhValue || null, zh: false }
    : enValue ? { value: enValue, zh: false } : { value: zhValue || null, zh: !!zhValue });
  const enQs = en && Array.isArray(en.questions) && en.questions.length ? en.questions : null;
  return {
    place: pick(en && en.place, p.place),
    caption: pick(en && en.caption, p.caption),
    holding: pick(en && en.holding, p.holding),
    questions: { value: enQs || p.questions, zh: !!en && !enQs },
  };
}
function tagZh(node, zh) { if (zh) node.lang = "zh-Hant"; else node.removeAttribute("lang"); return node; }
const placeText = c => c.place.value || t("photo.placeUnknown");
function stillAlt(p, c) {
  return c.place.value ? t("photo.stillAlt", { place: c.place.value, year: p.year })
                       : t("photo.stillAltNoPlace", { year: p.year });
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
const walkIn = $("walk-in"), walkOut = $("walk-out"), mount = $("mount");
const aiToggle = $("ai-toggle"), overlay = $("ai-overlay"), printSheets = $("print-sheets");
const noteSlot = $("note-slot"), aiLegend = $("ai-legend");
const cover = $("cover"), coverBoard = $("cover-board");
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
let aiOn = false, aiToken = 0;
const narrow = () => window.matchMedia("(max-width: 43.75rem)").matches;
// Recording hook: the walkthrough script slows CSS animations (CDP) and sets this to match.
let animSpeed = 1;

const langToggle = $("lang-toggle");
let renderer = null, scene = null, current = -1, walking = false, range = 0.5, token = 0, flipping = false;
const pointer = { x: 0, y: 0 }, view = { x: 0, y: 0 };
let lastInput = -1e9;

// Album mounts: how each photo is fixed to the page, cycled by its place in the album. One kind per photo,
// never mixed. Decoration only (hidden from screen readers), placed on the paper border around the photo.
// The contents page has small prints close together: only mounts that stay near the top edge or corners.
const BRASS = ["brass tl", "brass tr", "brass bl", "brass br"];
const TAPE_COLORS = ["kraft", "sage", "terracotta", "gold", "slate", "rose"];
const GRID_MOUNTS = [
  ["tape top kraft"], BRASS, ["clip"], ["tape top sage"],
  ["tape top terracotta"], ["tape top slate"], ["tape top gold"], ["tape top rose"],
];
const PAGE_MOUNTS = [
  ["tape tl kraft", "tape tr kraft"],
  BRASS,
  ["tape top sage"],
  ["clip"],
  ["tape tl terracotta", "tape tr terracotta"],
  ["tape top gold"],
  ["tape tl slate", "tape tr slate"],
  ["tape top rose"],
];
function shuffle(list) {
  const a = [...list];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}
// Build a varied, non-repeating grid mount plan: tapes on one parity of the 4-column checkerboard and
// shuffled brass/clips on the other, so no two horizontal or vertical neighbours share a mount kind,
// and every tape draws a distinct random vintage colour before any colour repeats.
function planGridMounts(count) {
  const tapeParity = Math.random() < 0.5 ? 0 : 1;
  let others = [], colors = [];
  const nextOther = () => { if (!others.length) others = shuffle(["brass", "brass", "clip", "clip"]); return others.pop(); };
  const nextColor = () => { if (!colors.length) colors = shuffle(TAPE_COLORS); return colors.pop(); };
  return Array.from({ length: count }, (_, i) => {
    const parity = ((i >> 2) + (i & 3)) & 1;
    if (parity === tapeParity) return [`tape top ${nextColor()}`];
    return nextOther() === "brass" ? BRASS : ["clip"];
  });
}
function applyMount(frame, mount) {
  frame.querySelectorAll(":scope > .deco").forEach(n => n.remove());
  frame.append(...mount.map(name => {
    const s = element("span", { className: `deco ${name}` });
    if (name.includes("tape top")) s.style.setProperty("--tape-rot", `${(Math.random() * 4 - 2).toFixed(2)}deg`);
    s.setAttribute("aria-hidden", "true");
    return s;
  }));
}
function decorate(frame, mounts, index) { applyMount(frame, mounts[index % mounts.length]); }

// The note on the desk next to the buttons: what the current mode needs to say; nothing for the still photo.
function setStatus(text) { status.textContent = text; showNotes(); }
function showNotes() {
  const message = !!status.textContent;
  aiLegend.hidden = walking || message || !aiOn;
  noteSlot.classList.toggle("on", message || (!walking && aiOn));
}

const gridCards = [];                        // { p, a, place }: relabelled in place when the language changes
function buildGrid() {
  const grid = $("grid");
  const gridMounts = planGridMounts(ALBUM.length);
  ALBUM.forEach((p, i) => {
    const li = element("li", { className: "photo-card" });
    li.style.setProperty("--i", String(i));
    const a = element("a");
    a.href = `#/photo/${encodeURIComponent(p.id)}`;
    const img = element("img");
    img.src = p.still; img.alt = "";
    const print = element("span", { className: "print" });
    print.append(img);
    applyMount(print, gridMounts[i]);
    const label = element("span", { className: "label" });
    const place = element("span", { className: "place" });
    label.append(place,
                 element("span", { className: "year", text: String(p.year) }));
    a.append(print, label);
    li.append(a);
    grid.append(li);
    gridCards.push({ p, a, place });
  });
  updateGridText();
}
// Card labels only: no new nodes, mounts or reveal animation.
function updateGridText() {
  for (const { p, a, place } of gridCards) {
    const c = content(p), text = placeText(c);
    // 「町名・景物」 / "Kensei-chō · Vegetable stall" takes one line each
    place.replaceChildren(...text.split(/\s*[・·]\s*/).map(part =>
      tagZh(element("span", { className: "place-part", text: part }), c.place.zh)));
    a.setAttribute("aria-label", t("front.cardLabel", { place: text, year: p.year }));
  }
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
    // Freeze the print's size too, so a page lying still during the turn does not move at all.
    const shown = p.querySelector(".mount"), copy = c.querySelector(".mount");
    if (shown && copy) copy.style.width = `${shown.getBoundingClientRect().width}px`;
    return c;
  });
}
let finishFlip = null;
function flip(oldPages, dir) {
  finishFlip?.();
  const v = visibleView(), book = v.querySelector(".book");
  const side = dir > 0 ? "next" : "prev";
  v.classList.remove("fade-in", "slide-next", "slide-prev");   // also left over from a narrower window
  if (reduceMotion || narrow() || !oldPages || oldPages.length !== 2) {
    void v.offsetWidth;
    v.classList.add(reduceMotion || !oldPages ? "fade-in" : `slide-${side}`);
    return;
  }
  const newPages = snapshot(v);
  // Turning forward lifts the old right page and lays the new left page down; backward the mirror image.
  const lifted = dir > 0 ? oldPages[1] : oldPages[0];
  const landing = dir > 0 ? newPages[0] : newPages[1];
  const STRIPS = 6;
  const face = (pg, back, slice) => {
    const f = element("div", { className: `leaf-face ${back ? "leaf-back" : "leaf-front"}` });
    f.style.setProperty("--slice", String(slice));
    f.append(pg);
    return f;
  };
  // Chain STRIPS nested strips from the spine outward so the page curls in a smooth arc.
  const leaf = element("div", { className: `leaf ${side}` });
  leaf.style.setProperty("--n", String(STRIPS));
  let parent = leaf;
  for (let k = 0; k < STRIPS; k++) {
    const strip = element("div", { className: "strip" });
    const frontSlice = dir > 0 ? k : STRIPS - 1 - k;
    const backSlice = dir > 0 ? STRIPS - 1 - k : k;
    const last = k === STRIPS - 1;
    strip.append(face(last ? lifted : lifted.cloneNode(true), false, frontSlice),
                 face(last ? landing : landing.cloneNode(true), true, backSlice));
    parent.append(strip);
    parent = strip;
  }
  const under = element("div", { className: `flip-under ${side}` });
  under.append(dir > 0 ? oldPages[0] : oldPages[1]);
  const reveal = element("div", { className: `flip-cast ${side}-reveal` });
  const land = element("div", { className: `flip-cast ${side}-land` });
  const parts = [under, reveal, leaf, land];
  for (const n of parts) { n.setAttribute("aria-hidden", "true"); n.inert = true; }
  book.append(...parts);
  flipping = true;
  let timer = 0;
  const done = () => {
    if (finishFlip !== done) return;
    finishFlip = null;
    clearTimeout(timer);
    parts.forEach(n => n.remove());
    flipping = false;
  };
  finishFlip = done;
  leaf.addEventListener("animationend", e => { if (e.target === leaf) done(); });
  timer = setTimeout(done, 1400 / animSpeed);   // safety net
}

// ------------------------------------------------------------------ views
function showPhoto(index) {
  hideAI(); leave3D(false);
  current = index;
  const p = ALBUM[index];
  front.hidden = true; page.hidden = false;
  page.style.setProperty("--aspect", String(p.aspect || 1.5));
  still.src = p.still;
  $("photo-title").textContent = p.title;
  renderPhotoText(index);
  page.querySelector(".folio-left").textContent = String(2 * index + 3);
  page.querySelector(".folio-right").textContent = String(2 * index + 4);
  range = p.range;
  decorate(mount, PAGE_MOUNTS, index);
  for (const n of [ALBUM[index + 1], ALBUM[index - 1]]) if (n) { const im = new Image(); im.src = n.still; }
}

// Every language-dependent text of the photo spread; leaves the 3D view and the AI overlay as they are.
function renderPhotoText(index) {
  const p = ALBUM[index], c = content(p);
  still.alt = stillAlt(p, c);
  $("photo-place").replaceChildren(tagZh(element("span", { text: placeText(c) }), c.place.zh),
                                   element("span", { className: "year", text: String(p.year) }));
  const caption = $("caption");
  caption.hidden = !c.caption.value; caption.textContent = c.caption.value || ""; tagZh(caption, c.caption.zh);
  const credit = $("credit");
  credit.replaceChildren(`${p.author} · ${p.license} · `);
  const holding = c.holding.value;
  if (holding) credit.append(tagZh(link(holding.name, holding.url), c.holding.zh), " · ");
  credit.append(link(t("photo.source"), p.url));
  const qs = $("questions");
  qs.replaceChildren(...c.questions.value.map(q => tagZh(element("li", { text: q }), c.questions.zh)));
  document.querySelectorAll(".counter").forEach(n => {
    n.textContent = t("nav.counter", { current: index + 1, total: ALBUM.length });
  });
  document.title = t("meta.photoTitle", { place: c.place.value || p.title });
}

function showFront() {
  hideAI(); leave3D(false);
  current = -1;
  page.hidden = true; front.hidden = false;
  document.title = t("meta.frontTitle");
}

async function enter3D() {
  if (current < 0) return;
  hideAI();
  const p = ALBUM[current], my = ++token;
  setStatus("");
  if (!renderer) {
    try { renderer = createRenderer(canvas); } catch (e) { renderer = null; }
    if (!renderer) { setStatus(t("status.noWebGL")); return; }
  }
  walkIn.disabled = true; loading.hidden = false;
  try {
    const data = await loadSceneData(p);
    const sc = await renderer.build(data);
    if (my !== token) { renderer.dispose(sc); return; }
    renderer.dispose(scene); scene = sc;
  } catch (e) {
    if (my === token) { setStatus(t("status.sceneError")); walkIn.disabled = false; loading.hidden = true; }
    return;
  }
  walking = true; loading.hidden = true;
  view.x = view.y = pointer.x = pointer.y = 0; lastInput = performance.now();
  renderer.render(scene, range, 0, 0);
  // The still stays underneath while the canvas fades in (no dark flash); the opaque canvas then covers it.
  canvas.hidden = false; canvas.style.opacity = 0;
  requestAnimationFrame(() => { canvas.style.opacity = 1; });
  still.setAttribute("aria-hidden", "true");
  stage.classList.add("walking"); mount.classList.add("walking"); stage.tabIndex = 0;
  walkIn.hidden = true; walkIn.disabled = false; walkOut.hidden = false;
  showNotes(); hint.hidden = false; hint.style.opacity = 1;
  walkOut.focus();
  window.__album.ready = true;
}

function leave3D(focus = true) {
  token++;
  walking = false;
  canvas.hidden = true; still.removeAttribute("aria-hidden"); loading.hidden = true;
  stage.classList.remove("walking"); mount.classList.remove("walking"); stage.removeAttribute("tabindex");
  walkIn.hidden = false; walkIn.disabled = false; walkOut.hidden = true;
  hint.hidden = true;
  setStatus("");
  if (window.__album) window.__album.ready = false;
  if (focus) walkIn.focus();
}

// ------------------------------------------------------------------ AI transparency view
// Which pixels are the original person (never sent to a generative model) and which background M4 asked
// LaMa to fill. Drawn on its own canvas over the still; the photo's own pixels are never touched.

// <dilate> tests/test_album3d.py runs this block in Node against src/common/masks.py.
// Binary mask (Uint8Array, w x h) dilated with OpenCV's MORPH_ELLIPSE of size 2r + 1, pixel for pixel.
// Row y + dy of the result is the union of row y's runs widened by the ellipse's half-width at dy.
function dilateEllipse(mask, w, h, r) {
  if (r <= 0) return mask.slice();
  const half = Array.from({ length: 2 * r + 1 }, (_, i) => Math.round(Math.sqrt(r * r - (i - r) * (i - r))));
  const diff = new Int32Array((w + 1) * h), out = new Uint8Array(w * h);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w;) {
      if (!mask[y * w + x]) { x++; continue; }
      let end = x + 1;
      while (end < w && mask[y * w + end]) end++;
      for (let dy = Math.max(-r, -y); dy <= Math.min(r, h - 1 - y); dy++) {
        const row = (y + dy) * (w + 1), dx = half[dy + r];
        diff[row + Math.max(0, x - dx)]++; diff[row + Math.min(w, end + dx)]--;
      }
      x = end;
    }
  }
  for (let y = 0; y < h; y++) for (let x = 0, n = 0; x < w; x++) {
    n += diff[y * (w + 1) + x];
    out[y * w + x] = n > 0 ? 1 : 0;
  }
  return out;
}
// </dilate>

const aiLayers = {};                          // photo id -> finished overlay canvas, or null for "no person"
async function buildAILayer(p) {
  if (p.id in aiLayers) return aiLayers[p.id];
  const data = await loadSceneData(p), meta = data.meta, box = meta.person_bbox;
  if (!data.person || !box) return (aiLayers[p.id] = null);
  const im = new Image(); im.src = data.person; await im.decode();
  const r = Math.max(0, p.dilate_px ?? 15), pad = r + 2, W = meta.width, H = meta.height;
  const x0 = Math.max(0, box.x0 - pad), y0 = Math.max(0, box.y0 - pad);
  const w = Math.min(W, box.x1 + pad) - x0, h = Math.min(H, box.y1 + pad) - y0;
  const c = document.createElement("canvas"); c.width = W; c.height = H;
  const g = c.getContext("2d", { willReadFrequently: true });
  g.drawImage(im, box.x0, box.y0);
  const roi = g.getImageData(x0, y0, w, h), px = roi.data, person = new Uint8Array(w * h);
  for (let k = 0; k < w * h; k++) person[k] = px[4 * k + 3] >= 128 ? 1 : 0;
  const filled = dilateEllipse(person, w, h, r);
  // True when a 4-neighbour n pixels away is outside m: gives a crisp outline inside the region.
  const edge = (m, x, y, k, n) => (x >= n && !m[k - n]) || (x < w - n && !m[k + n])
                               || (y >= n && !m[k - n * w]) || (y < h - n && !m[k + n * w]);
  const paint = (k, R, G, B, A) => { px[4 * k] = R; px[4 * k + 1] = G; px[4 * k + 2] = B; px[4 * k + 3] = A; };
  for (let y = 0, k = 0; y < h; y++) for (let x = 0; x < w; x++, k++) {
    if (person[k]) {
      if (edge(person, x, y, k, 2)) paint(k, 10, 78, 70, 255); else paint(k, 64, 168, 148, 92);
    } else if (filled[k]) {
      if (edge(filled, x, y, k, 2)) paint(k, 122, 72, 0, 235);
      else if ((x + y) % 10 < 3) paint(k, 150, 88, 0, 225);      // diagonal hatch
      else paint(k, 244, 182, 52, 176);
    } else paint(k, 0, 0, 0, 0);
  }
  g.clearRect(0, 0, W, H);
  g.putImageData(roi, x0, y0);
  return (aiLayers[p.id] = c);
}

async function showAI() {
  if (current < 0) return;
  leave3D(false);                             // also cancels a 3D scene that is still loading
  const p = ALBUM[current], my = ++aiToken;
  aiOn = true; aiToggle.setAttribute("aria-pressed", "true"); showNotes();
  loading.hidden = p.id in aiLayers;
  let layer;
  try {
    await still.decode().catch(() => {});
    layer = await buildAILayer(p);
  } catch (e) {
    if (my === aiToken) { hideAI(); setStatus(t("status.aiError")); }
    return;
  }
  if (my !== aiToken) return;
  loading.hidden = true;
  if (!layer) { hideAI(); setStatus(t("status.noPerson")); return; }
  // Same pixel grid as the still; M1 only cuts up to 7 px off the right and bottom, so (0, 0) lines up.
  overlay.width = still.naturalWidth || layer.width; overlay.height = still.naturalHeight || layer.height;
  overlay.getContext("2d").drawImage(layer, 0, 0);
  overlay.hidden = false;
}
function hideAI() {
  aiToken++;
  if (!aiOn) return;
  aiOn = false; aiToggle.setAttribute("aria-pressed", "false");
  overlay.hidden = true; loading.hidden = true;
  setStatus("");
}
const toggleAIView = (on = !aiOn) => (on ? showAI() : hideAI());

// ------------------------------------------------------------------ A4 worksheets (shown only in print)
function worksheet(p) {
  const c = content(p);
  const sheet = element("section", { className: "sheet" });
  const head = element("h1", { className: "sheet-place" });
  head.append(tagZh(element("span", { text: placeText(c) }), c.place.zh),
              element("span", { className: "year", text: String(p.year) }));
  const img = element("img", { className: "sheet-photo" });
  img.src = p.still; img.alt = stillAlt(p, c);
  const facts = element("div", { className: "sheet-facts" });
  const title = element("p", { className: "sheet-title", text: p.title }); title.lang = "en";
  facts.append(title);
  if (c.caption.value) facts.append(tagZh(element("p", { text: c.caption.value }), c.caption.zh));
  const credit = element("p", { text: [p.author, p.license].join(" · ") });
  const holding = c.holding.value;
  if (holding) credit.append(" · ", tagZh(element("span", { text: t("sheet.holding", { name: holding.name }) }), c.holding.zh));
  facts.append(credit, element("p", { className: "sheet-url", text: t("sheet.source", { url: p.url }) }));
  if (holding) facts.append(element("p", { className: "sheet-url", text: t("sheet.holdingPage", { url: holding.url }) }));
  const qs = element("ol");
  qs.append(...c.questions.value.map(q => tagZh(element("li", { text: q }), c.questions.zh)));
  const lines = element("div", { className: "sheet-lines" });
  for (let i = 0; i < 4; i++) lines.append(element("span"));
  const tip = element("aside", { className: "sheet-tip" });
  // the front page's list is already in the active language (applyStaticText)
  tip.append(element("h2", { text: t("guide.heading") }), document.querySelector("#front .note ol").cloneNode(true));
  sheet.append(head, img, facts, element("h2", { text: t("talk.heading") }), qs,
               element("h2", { text: t("talk.story") }), lines, tip);
  return sheet;
}
// From the contents: one sheet per photo. From a photo: that photo only. Rebuilt when the language changes.
function fillPrintSheets() {
  const key = `${current}:${lang}`;
  if (printSheets.dataset.for === key) return;
  printSheets.dataset.for = key;
  printSheets.replaceChildren(...(current < 0 ? ALBUM : [ALBUM[current]]).map(worksheet));
}
async function printWorksheets() {
  fillPrintSheets();
  await Promise.allSettled([...printSheets.querySelectorAll("img")].map(im => im.decode()));
  window.print();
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
  hideAI(); leave3D(false); finishFlip?.();      // before copying, so the page that stays looks the same
  const old = snapshot(visibleView());
  if (routed) document.body.classList.remove("reveal");   // deal the cards in once, not on every page turn
  if (i >= 0) showPhoto(i); else showFront();
  window.scrollTo(0, 0);
  if (routed) flip(old, dir);
  routed = true;
  fillPrintSheets();                             // ready early, so Ctrl+P finds the photos loaded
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
  enter3D, leave3D, toggleAIView,
  get aiView() { return aiOn && !overlay.hidden; },
  render(ux, uy) { if (scene) renderer.render(scene, range, ux, uy); },
  setRange(r) { range = r; }, get range() { return range; },
  get flipping() { return flipping; },
  set animSpeed(v) { animSpeed = v; },
  get lang() { return lang; }, setLang,
};

// ------------------------------------------------------------------ language switch
// Static texts of the page (data-i18n: text, data-i18n-aria: aria-label), the grid labels and the title.
function applyLang() {
  document.documentElement.lang = t("meta.htmlLang");
  document.querySelectorAll("[data-i18n]").forEach(n => { n.textContent = t(n.dataset.i18n); });
  document.querySelectorAll("[data-i18n-aria]").forEach(n => { n.setAttribute("aria-label", t(n.dataset.i18nAria)); });
  updateGridText();
  if (current < 0) document.title = t("meta.frontTitle");
}
function setLang(next) {
  const want = normLang(next);
  if (!want || !I18N[want]) return lang;
  finishFlip?.();                              // a turning page carries copies of the old text
  lang = want;
  try { localStorage.setItem(LANG_KEY, lang); } catch (e) { /* storage blocked on file:// */ }
  applyLang();
  if (!cover.hidden) placeCover();
  setStatus("");
  if (current >= 0) renderPhotoText(current);
  fillPrintSheets();
  return lang;
}
langToggle.hidden = !(I18N["zh-Hant"] && I18N.en);
langToggle.addEventListener("click", () => setLang(lang === "en" ? "zh-Hant" : "en"));

// ------------------------------------------------------------------ controls
walkIn.addEventListener("click", enter3D);
walkOut.addEventListener("click", () => leave3D());
document.querySelectorAll("[data-step]").forEach(b =>
  b.addEventListener("click", () => go(current + Number(b.dataset.step))));
aiToggle.addEventListener("click", () => toggleAIView());
document.querySelectorAll("[data-print]").forEach(b => b.addEventListener("click", printWorksheets));
window.addEventListener("beforeprint", () => { hideAI(); leave3D(false); fillPrintSheets(); });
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
  if (e.key === "Escape" && aiOn) hideAI();
  else if (e.key === "Escape" && walking) leave3D();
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
  if (narrow()) {                               // below the language switch
    Object.assign(coverBoard.style, { left: "4vw", top: "calc(3.9rem + 2vh)", width: "92vw", height: "calc(94vh - 3.9rem)" });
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
  document.body.classList.remove("closed", "opening-book", "cover-landed", "cover-shown");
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
  // Once the cover lands over the left half, uncover the real left page underneath and fade the endpaper out.
  setTimeout(() => {
    document.body.classList.add("cover-landed");
    void coverBoard.offsetWidth;
    cover.classList.add("landed");
  }, 1250 / animSpeed);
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
cover.addEventListener("click", e => { if (!e.target.closest?.("#lang-toggle")) openCover(e); });
cover.addEventListener("wheel", openCover, { passive: true });
cover.addEventListener("touchmove", openCover, { passive: true });
document.addEventListener("keydown", e => {
  if (e.target.closest?.("#lang-toggle")) return;   // Enter / Space switch the language, not open the cover
  if (!cover.hidden && ["ArrowDown", "ArrowRight", "PageDown", " ", "Enter"].includes(e.key)) { e.preventDefault(); openCover(e); }
});

applyLang();
buildGrid();
route();
requestAnimationFrame(tick);
