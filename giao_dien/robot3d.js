// Mô hình robot 3D chuyển động theo số liệu của mạch. Lưới và công thức động học lấy từ lap_rap_3d.html
// (file gửi nhóm 20/12/2026), xem tao_robot3d.py. Trục: x dọc ray, y về phía cây, z lên; đơn vị mm.
// index.html gọi: Robot3D.capNhat(state) · matTinHieu() · dien() · nhin(ten) · nhanTen(bat).
"use strict";
window.Robot3D = (() => {
// ---- thông số phải khớp robot thật: thấy hình chạy ngược / sai góc thì sửa ở đây rồi tải lại trang
const CAU_HINH = {
  XUNG_MOI_VONG: 1980,      // encoder GA25: 11 xung × 4 cạnh × hộp số 45 (chưa đo thật)
  ENC_TRAI: 1, ENC_PHAI: 1, // đổi thành -1 nếu bánh tiến mà hình quay lùi
  SERVO_GIUA: 90,           // góc servo khi tay quay ở giữa (xung 1500 µs)
  SERVO_CHIEU: -1,          // -1: tăng góc là kẹp; 1: tăng góc là mở (chưa thử thật)
};
const PHI_TRAI_50 = 11.03;  // góc ngón khi ôm trái Ø50
const R_BANH = 32.5;

const cv = document.getElementById("cv"), lopNhan = document.getElementById("nhan3d"), bao3d = document.getElementById("bao3d");
const gl = cv.getContext("webgl2", {antialias: true});
const TRONG = {capNhat() {}, matTinHieu() {}, dien() {}, nhin() {}, nhanTen() {}, dangDien: () => false};
if (!gl) { bao3d.textContent = "Trình duyệt này không có WebGL2 nên không vẽ được 3D. Mở bằng Chrome hoặc Edge mới."; return TRONG; }

// ------------------------------------------------------------------ toán (ma trận 3x3 theo hàng)
const V = {
  add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
  mul: (a, s) => [a[0] * s, a[1] * s, a[2] * s], dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  len: (a) => Math.hypot(a[0], a[1], a[2]), nrm: (a) => V.mul(a, 1 / Math.hypot(a[0], a[1], a[2])),
};
const I3 = [1, 0, 0, 0, 1, 0, 0, 0, 1], RAD = Math.PI / 180;
function mm3(A, B) { const C = new Array(9); for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) C[r * 3 + c] = A[r * 3] * B[c] + A[r * 3 + 1] * B[3 + c] + A[r * 3 + 2] * B[6 + c]; return C; }
function mv3(A, v) { return [A[0] * v[0] + A[1] * v[1] + A[2] * v[2], A[3] * v[0] + A[4] * v[1] + A[5] * v[2], A[6] * v[0] + A[7] * v[1] + A[8] * v[2]]; }
function rz(a) { const c = Math.cos(a), s = Math.sin(a); return [c, -s, 0, s, c, 0, 0, 0, 1]; }
function rx(a) { const c = Math.cos(a), s = Math.sin(a); return [1, 0, 0, 0, c, -s, 0, s, c]; }
function frame(x, z) { x = V.nrm(x); z = V.nrm(z); const y = V.cross(z, x); return [x[0], y[0], z[0], x[1], y[1], z[1], x[2], y[2], z[2]]; }
function persp(fov, asp, n, f) { const t = 1 / Math.tan(fov / 2), m = new Float32Array(16); m[0] = t / asp; m[5] = t; m[10] = (f + n) / (n - f); m[11] = -1; m[14] = 2 * f * n / (n - f); return m; }
function lookAt(e, c, u) {
  const z = V.nrm(V.sub(e, c)), x = V.nrm(V.cross(u, z)), y = V.cross(z, x);
  return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -V.dot(x, e), -V.dot(y, e), -V.dot(z, e), 1]);
}
function mul4(a, b) { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k]; o[c * 4 + r] = s; } return o; }

// ------------------------------------------------------------------ shader
function sh(type, src) { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; }
function prog(vs, fs, names) {
  const p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
  const u = {p}; for (const n of names) u[n] = gl.getUniformLocation(p, n); return u;
}
const P1 = prog(`#version 300 es
layout(location=0) in vec3 aP; uniform mat4 uVP, uM; uniform vec3 uO, uH; out vec3 vW;
void main(){ vec4 w = uM * vec4(uO + aP * uH, 1.0); vW = w.xyz; gl_Position = uVP * w; }`, `#version 300 es
precision highp float; in vec3 vW; uniform vec3 uC, uEye, uHc; uniform float uA, uHi, uXam; out vec4 o;
void main(){
  vec3 n = normalize(cross(dFdx(vW), dFdy(vW))), v = normalize(uEye - vW);
  if (dot(n, v) < 0.0) n = -n;
  vec3 L1 = normalize(vec3(0.45, -0.55, 0.75)), L2 = normalize(vec3(-0.6, 0.65, 0.35));
  float d = 0.36 + 0.48 * max(dot(n, L1), 0.0) + 0.22 * max(dot(n, L2), 0.0) + 0.14 * max(dot(n, v), 0.0);
  vec3 c = uC * d + pow(max(dot(reflect(-L1, n), v), 0.0), 28.0) * 0.16;
  c = mix(c, uHc, uHi);
  c = mix(c, vec3(dot(c, vec3(0.3, 0.59, 0.11))) * 0.45 + 0.45, uXam);
  o = vec4(c, uA);
}`, ["uVP", "uM", "uO", "uH", "uC", "uEye", "uHc", "uA", "uHi", "uXam"]);
// sàn kẻ ô 100 mm: trôi ngược lại khi xe chạy nên thấy được xe đang đi
const P2 = prog(`#version 300 es
layout(location=0) in vec2 aP; uniform mat4 uVP; out vec2 vW;
void main(){ vW = aP * 6000.0; gl_Position = uVP * vec4(vW, -4.0, 1.0); }`, `#version 300 es
precision highp float; in vec2 vW; uniform float uX; out vec4 o;
float ke(vec2 p, float b){ vec2 g = abs(fract(p / b - 0.5) - 0.5) * b / fwidth(p); return 1.0 - min(min(g.x, g.y), 1.0); }
void main(){
  vec2 p = vW + vec2(uX, 0.0); float mo = 1.0 - smoothstep(900.0, 3600.0, length(vW));
  float k = max(ke(p, 100.0) * 0.30, ke(p, 500.0) * 0.65);
  o = vec4(mix(vec3(0.89, 0.905, 0.92), vec3(0.62, 0.67, 0.73), k), mo);
}`, ["uVP", "uX"]);
const san = gl.createVertexArray(); gl.bindVertexArray(san);
gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0); gl.bindVertexArray(null);

// ------------------------------------------------------------------ trạng thái
// z, y: mm tính từ công tắc gốc; phi: góc ngón (°); bt, bp: góc bánh trái / phải (rad)
const HIEN = {z: 400, y: 174, phi: 0, bt: 0, bp: 0}, DICH = {...HIEN};
let K = null, MESH = [], MI = {}, TINH = [], DONG = [], CANH = [], VE = [], vao = null, coTin = false, coTrai = false, coNhan = true;
let phim = null;            // đang diễn trên hình: {t0, trai}
let bt0 = null, bp0 = null;

const xe = () => (HIEN.bt + HIEN.bp) / 2 * R_BANH;       // quãng xe đã đi dọc ray (mm)
function phiTheoServo(sv) {
  const th = Math.max(-39.4, Math.min(39.4, (sv - CAU_HINH.SERVO_GIUA) * CAU_HINH.SERVO_CHIEU)) * RAD;
  return Math.asin((K.S_MID + K.R_CRANK * Math.sin(th)) / K.ARM) / RAD;
}
function nhomXf(g) {
  const ZC = K.ZC_MIN + HIEN.z, YE = K.YEND_MIN + HIEN.y, phi = HIEN.phi * RAD;
  if (g === "0") return [I3, [0, 0, 0]];
  if (g === "Z") return [I3, [0, 0, ZC]];
  if (g === "Y") return [I3, [0, YE, ZC + K.ZB_OFF]];
  const Rg = [0, -1, 0, 1, 0, 0, 0, 0, 1], tg = [K.XB, YE + K.G_OFF_Y, ZC + K.ZB_OFF + K.G_OFF_Z];
  const s = K.ARM * Math.sin(phi), th = Math.asin(Math.max(-1, Math.min(1, (s - K.S_MID) / K.R_CRANK)));
  if (g === "G") return [Rg, tg];
  if (g === "Gs") return [Rg, V.add(tg, mv3(Rg, [s, 0, 0]))];
  if (g === "Gc") { const Rc = rz(-th), c = [K.X_SERVO, 0, 0]; return [mm3(Rg, Rc), V.add(tg, mv3(Rg, V.sub(c, mv3(Rc, c))))]; }
  const Ra = rx(K.ANG[+g[1]] * RAD), off = mv3(Ra, V.sub([0, K.RP, 0], mv3(rz(phi), [0, K.RP, 0])));
  return [mm3(Rg, mm3(Ra, rz(phi))), V.add(tg, mv3(Rg, off))];
}
function maTran(it, G) {
  const Rw = mm3(G[0], it.R), tw = V.add(mv3(G[0], it.t), G[1]), s = it.sz || 1, m = new Float32Array(16);
  for (let c = 0; c < 3; c++) for (let r = 0; r < 3; r++) m[c * 4 + r] = Rw[r * 3 + c] * (c === 2 ? s : 1);
  m[12] = tw[0]; m[13] = tw[1]; m[14] = tw[2]; m[15] = 1; return m;
}
// đai (đoạn thẳng dài ngắn theo vị trí) và xích cáp: tính giống hệt lap_rap_3d.html
function doanDai(P, Q, w) {
  const d = V.sub(Q, P), L = V.len(d); if (L < 1e-6) return null;
  const z = V.mul(d, 1 / L), x = V.cross(w, z);
  return {m: MI.DAI, R: frame(x, z), t: V.sub(P, V.mul(V.nrm(x), 0.69)), sz: L};
}
function daiXich() {
  const ZC = K.ZC_MIN + HIEN.z, YE = K.YEND_MIN + HIEN.y, out = [], x = K.COL_X0 - K.V_BELT, xb = K.XB + 10 + K.V_BELT;
  out.push(doanDai([x, K.ZBELT_Y, K.ZB_END[0]], [x, K.ZBELT_Y, ZC - K.ZIDLER_DZ], [0, 1, 0]));
  out.push(doanDai([x, K.ZBELT_Y, ZC + K.ZIDLER_DZ], [x, K.ZBELT_Y, K.ZB_END[1]], [0, 1, 0]));
  out.push(doanDai([xb, YE + K.YB_END[1], ZC], [xb, K.YO - K.YIDLER_DY, ZC], [0, 0, 1]));
  out.push(doanDai([xb, K.YO + K.YIDLER_DY, ZC], [xb, YE + K.YB_END[0], ZC], [0, 0, 1]));
  const R = K.CH_R, zc = K.CH_ZC, x1 = K.CH_XL - R;
  const duong = (them) => {
    const xc = (K.CH_XF + x1 + 1.5 * Math.PI * R + (ZC - K.CH_DZ - zc) - K.CH_L - them) / 2;
    const L1 = K.CH_XF - xc, L2 = L1 + Math.PI * R, L3 = L2 + x1 - xc, L4 = L3 + Math.PI * R / 2;
    return (s) => {
      if (s <= L1) return [K.CH_XF - s, K.CH_Y, zc + R];
      if (s <= L2) { const a = (s - L1) / R; return [xc - R * Math.sin(a), K.CH_Y, zc + R * Math.cos(a)]; }
      if (s <= L3) return [xc + s - L2, K.CH_Y, zc - R];
      if (s <= L4) { const a = (s - L3) / R; return [x1 + R * Math.sin(a), K.CH_Y, zc - R * Math.cos(a)]; }
      return [K.CH_XL, K.CH_Y, zc + s - L4];
    };
  };
  let them = 0, pts = [];
  for (let n = 0; n < 6; n++) {
    const at = duong(them); let s = 0; pts = [at(0)];
    for (let i = 0; i < K.CH_N; i++) {
      let a = s + K.CH_PITCH - 0.01, b = s + K.CH_PITCH * 1.1;
      for (let k = 0; k < 30; k++) { const m = (a + b) / 2; if (V.len(V.sub(at(m), pts[i])) < K.CH_PITCH) a = m; else b = m; }
      s = (a + b) / 2; pts.push(at(s));
    }
    them = s - K.CH_L;
  }
  for (let i = 0; i < K.CH_N; i++) {
    const tg = V.nrm(V.sub(pts[i + 1], pts[i]));
    out.push({m: MI.mat_xich, R: frame(V.cross([0, 1, 0], tg), tg), t: pts[i], sz: 1});
  }
  return out.filter(Boolean);
}

let khoaDai = "", DAI = [];
function dungHinh() {
  const G = {}; for (const g of ["Z", "Y", "G", "Gs", "Gc", "G0", "G1", "G2"]) G[g] = nhomXf(g);
  VE = TINH.slice();
  for (const it of DONG) {
    if (it.banh) { it.M = maTran({R: mm3(it.R, rz(it.banh * (it.banh > 0 ? HIEN.bt : HIEN.bp))), t: it.t, sz: 1}, [I3, [0, 0, 0]]); }
    else if (it.kep) { if (!(phim ? phim.kep : coTrai)) continue; it.M = maTran(it, G.G); }
    else it.M = maTran(it, G[it.g]);
    VE.push(it);
  }
  const X = xe();
  for (const it of CANH) {
    if (it.dau && phim && phim.hai) { if (!phim.roi) continue; it.M = maTran({R: it.R, t: phim.roi, sz: 1}, [I3, [0, 0, 0]]); }
    else it.M = maTran(it, [I3, [it.ray ? 0 : -X, 0, 0]]);
    VE.push(it);
  }
  const kd = HIEN.z.toFixed(2) + "|" + HIEN.y.toFixed(2);
  if (kd !== khoaDai) { khoaDai = kd; DAI = daiXich(); for (const it of DAI) { it.mesh = MESH[it.m]; it.M = maTran(it, [I3, [0, 0, 0]]); } }
  for (const it of DAI) VE.push(it);
}

// ------------------------------------------------------------------ camera
const GOC = {
  "3D": [-0.95, 0.24, 3250, [-60, 120, 770]], "Trước": [0, 0.05, 3100, [0, 150, 760]], "Bên": [-Math.PI / 2, 0.05, 3100, [-80, 120, 760]],
  "Trên": [-Math.PI / 2, 1.5, 1900, [-80, 120, 300]], "Bàn Z": [-0.6, 0.35, 620, "Z"], "Ngàm": [-0.35, 0.30, 430, "G"],
};
const CAM = {az: 0, el: 0, dist: 1, tgt: [0, 0, 0], fov: 0.62, theo: null};
let VP = null, EYE = null, moc = null;
const tamNhom = (g) => g === "Z" ? [70, 0, K.ZC_MIN + HIEN.z] : V.add(nhomXf("G")[1], [0, 30, 0]);
function nhin(ten) {
  const g = GOC[ten]; if (!g || !K) return;
  CAM.az = g[0]; CAM.el = g[1]; CAM.theo = typeof g[3] === "string" ? g[3] : null;
  CAM.dist = CAM.theo ? g[2] : g[2] * Math.max(1, 0.62 * cv.clientHeight / Math.max(1, cv.clientWidth));
  moc = CAM.theo ? tamNhom(CAM.theo) : null; CAM.tgt = (moc || g[3]).slice(); veLai();
}
function mat() { const c = Math.cos(CAM.el); return V.add(CAM.tgt, V.mul([c * Math.cos(CAM.az), c * Math.sin(CAM.az), Math.sin(CAM.el)], CAM.dist)); }
function truc() { const f = V.nrm(V.sub(CAM.tgt, mat())), r = V.nrm(V.cross(f, [0, 0, 1])); return {r, u: V.cross(r, f)}; }
const mmMoiPx = () => CAM.dist * Math.tan(CAM.fov / 2) * 2 / cv.clientHeight;
function doi(dx, dy) { const {r, u} = truc(), k = mmMoiPx(); CAM.tgt = V.add(CAM.tgt, V.add(V.mul(r, -dx * k), V.mul(u, dy * k))); }
function xoay(dx, dy) { CAM.az -= dx * 0.006; CAM.el = Math.max(-0.1, Math.min(1.55, CAM.el + dy * 0.006)); }
function phong(q, cx, cy) {
  const nd = Math.max(120, Math.min(7000, CAM.dist * q)); q = nd / CAM.dist;
  const b = cv.getBoundingClientRect(), {r, u} = truc(), k = mmMoiPx();
  CAM.tgt = V.add(CAM.tgt, V.add(V.mul(r, (cx - b.left - b.width / 2) * k * (1 - q)), V.mul(u, (b.height / 2 - cy + b.top) * k * (1 - q))));
  CAM.dist = nd;
}
let keo = null; const ngon = new Map();
cv.addEventListener("contextmenu", (e) => e.preventDefault());
cv.addEventListener("pointerdown", (e) => { cv.setPointerCapture(e.pointerId); ngon.set(e.pointerId, [e.clientX, e.clientY]); keo = e.button > 0 || e.shiftKey ? doi : xoay; });
cv.addEventListener("pointermove", (e) => {
  const cu = ngon.get(e.pointerId); if (!cu) return;
  const dx = e.clientX - cu[0], dy = e.clientY - cu[1]; ngon.set(e.pointerId, [e.clientX, e.clientY]);
  if (ngon.size === 2) {
    const o = [...ngon].find(([k]) => k !== e.pointerId)[1];
    const d1 = Math.hypot(cu[0] - o[0], cu[1] - o[1]), d2 = Math.hypot(e.clientX - o[0], e.clientY - o[1]);
    doi(dx / 2, dy / 2); if (d1 > 0 && d2 > 0) phong(d1 / d2, (e.clientX + o[0]) / 2, (e.clientY + o[1]) / 2);
  } else keo(dx, dy);
  veLai();
});
for (const t of ["pointerup", "pointercancel"]) cv.addEventListener(t, (e) => ngon.delete(e.pointerId));
cv.addEventListener("wheel", (e) => {
  e.preventDefault(); const dy = e.deltaY * (e.deltaMode === 1 ? 33 : 1);
  phong(Math.exp(Math.max(-400, Math.min(400, dy)) * 0.0013), e.clientX, e.clientY); veLai();
}, {passive: false});

// ------------------------------------------------------------------ nhãn chữ trên hình
const CAM_SANG = [1.0, 0.45, 0.0];
const NHAN = [   // [chữ, bên, chỉ số ngõ vào (-1: không phải công tắc)]
  {chu: "Z trên", ben: -1, i: 1}, {chu: "Z dưới", ben: -1, i: 0}, {chu: "Y trước", ben: 1, i: 3}, {chu: "Y sau", ben: 1, i: 2},
];
const SVG = "http://www.w3.org/2000/svg", net = document.createElementNS(SVG, "svg"); lopNhan.appendChild(net);
for (const n of NHAN) {
  n.el = document.createElement("span"); n.el.textContent = n.chu; lopNhan.appendChild(n.el);
  n.duong = document.createElementNS(SVG, "line"); net.appendChild(n.duong);
}
function chieu(p) {
  const w = VP[3] * p[0] + VP[7] * p[1] + VP[11] * p[2] + VP[15]; if (w <= 0) return null;
  return [((VP[0] * p[0] + VP[4] * p[1] + VP[8] * p[2] + VP[12]) / w * 0.5 + 0.5) * cv.clientWidth,
    (0.5 - (VP[1] * p[0] + VP[5] * p[1] + VP[9] * p[2] + VP[13]) / w * 0.5) * cv.clientHeight];
}
function veNhan() {
  lopNhan.style.display = coNhan ? "" : "none"; if (!coNhan) return;
  for (const ben of [-1, 1]) {
    const ds = NHAN.filter((n) => n.ben === ben);
    for (const n of ds) n.p = n.it && chieu([n.it.M[12], n.it.M[13], n.it.M[14]]);
    const co = ds.filter((n) => n.p).sort((a, b) => a.p[1] - b.p[1]);
    if (co.length === 2 && co[1].p[1] - co[0].p[1] < 26) { const g = (co[0].p[1] + co[1].p[1]) / 2; co[0].ny = g - 13; co[1].ny = g + 13; }
    else co.forEach((n) => { n.ny = n.p[1]; });
    for (const n of ds) {
      n.el.style.display = n.duong.style.display = n.p ? "" : "none"; if (!n.p) continue;
      const on = !!(vao && vao[n.i]) && !phim, nx = n.p[0] + ben * 70;
      n.el.style.transform = `translate(${nx}px,${n.ny}px) translate(${ben < 0 ? "-100%" : "0"},-50%)`;
      n.el.classList.toggle("on", on); n.duong.classList.toggle("on", on);
      for (const [k, v] of [["x1", n.p[0]], ["y1", n.p[1]], ["x2", nx], ["y2", n.ny]]) n.duong.setAttribute(k, v);
    }
  }
}

// ------------------------------------------------------------------ vẽ
function motCai(d, a) {
  const hi = d.ct !== undefined && vao && vao[d.ct] && !phim ? 0.85 : 0;
  gl.uniformMatrix4fv(P1.uM, false, d.M); gl.uniform3fv(P1.uO, d.mesh.o); gl.uniform3fv(P1.uH, d.mesh.h);
  gl.uniform3fv(P1.uC, d.mesh.col); gl.uniform1f(P1.uA, a); gl.uniform1f(P1.uHi, hi);
  gl.bindVertexArray(d.mesh.vao); gl.drawElements(gl.TRIANGLES, d.mesh.n, d.mesh.type, 0);
}
function ve() {
  const r = Math.min(window.devicePixelRatio || 1, 2), W = Math.round(cv.clientWidth * r), H = Math.round(cv.clientHeight * r);
  if (!W || !H) return;
  if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
  if (CAM.theo) { const m = tamNhom(CAM.theo); CAM.tgt = V.add(CAM.tgt, V.sub(m, moc)); moc = m; }
  EYE = mat(); VP = mul4(persp(CAM.fov, W / H, Math.max(5, CAM.dist / 40), 16000), lookAt(EYE, CAM.tgt, [0, 0, 1]));
  gl.viewport(0, 0, W, H); gl.clearColor(0.933, 0.945, 0.957, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST);
  gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
  gl.enable(gl.BLEND); gl.useProgram(P2.p); gl.uniformMatrix4fv(P2.uVP, false, VP); gl.uniform1f(P2.uX, xe() % 500);
  gl.bindVertexArray(san); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.disable(gl.BLEND);
  gl.useProgram(P1.p); gl.uniformMatrix4fv(P1.uVP, false, VP); gl.uniform3fv(P1.uEye, EYE); gl.uniform3fv(P1.uHc, CAM_SANG);
  gl.uniform1f(P1.uXam, coTin || phim ? 0 : 0.75);
  const trong = [];
  for (const d of VE) { if (d.mesh.trong) trong.push(d); else motCai(d, 1); }
  gl.enable(gl.BLEND); gl.depthMask(false);
  for (const d of trong) motCai(d, 0.3);
  gl.depthMask(true); gl.disable(gl.BLEND); gl.bindVertexArray(null);
  veNhan();
}

// ------------------------------------------------------------------ vòng lặp: chỉ vẽ khi có gì đổi
let raf = 0, tTruoc = 0, canVe = false;
function veLai() { canVe = true; if (!raf && K) { tTruoc = performance.now(); raf = requestAnimationFrame(khung); } }
function khung(now) {
  raf = 0; const dt = Math.min(0.1, Math.max(0, (now - tTruoc) / 1000)); tTruoc = now;
  let dong = false;
  if (phim) { buocPhim(now); dong = true; }
  else {
    // số liệu về 10 lần/giây: đuổi theo mượt với độ trễ khoảng 0,1 giây
    const a = 1 - Math.exp(-dt / 0.09);
    for (const k in HIEN) {
      const d = DICH[k] - HIEN[k]; if (!d) continue;
      if (Math.abs(d) < 0.005) HIEN[k] = DICH[k]; else HIEN[k] += d * a;
      dong = true;
    }
  }
  if (dong || canVe) { canVe = false; dungHinh(); ve(); }
  if (dong) raf = requestAnimationFrame(khung);
}
new ResizeObserver(veLai).observe(cv);

// ------------------------------------------------------------------ diễn trên hình: hái trái cao nhất rồi thả vào rổ
function buocPhim(now) {
  const zH = phim.traiZ, yH = phim.traiY, M = K.PHI[1], P = PHI_TRAI_50;
  const seq = [[0, 0, 0, M], [2.4, zH, 0, M], [4.0, zH, yH, M], [4.7, zH, yH, P], [5.4, zH - 45, yH, P], [7.0, zH - 45, 0, P],
    [9.2, 0, 0, P], [9.7, 0, 0, M], [10.6, 0, 0, M]];
  const T = seq[seq.length - 1][0], t = ((now - phim.t0) / 1000) % T;
  let k = 0; while (k < seq.length - 2 && seq[k + 1][0] <= t) k++;
  const a = seq[k], b = seq[k + 1], u = (t - a[0]) / (b[0] - a[0]), e = u * u * (3 - 2 * u);
  HIEN.z = a[1] + (b[1] - a[1]) * e; HIEN.y = a[2] + (b[2] - a[2]) * e; HIEN.phi = a[3] + (b[3] - a[3]) * e;
  phim.kep = t >= 4.7 && t < 9.35; phim.hai = t >= 4.7; phim.roi = null;
  if (t >= 9.35) {   // rơi xuống rổ
    const p = V.add(nhomXf("G")[1], [0, K.XC, 0]), r = t - 9.35;
    phim.roi = [p[0], p[1], Math.max(170, p[2] - 4900 * r * r)];
  }
}
function dien() {
  if (!K) return;
  if (phim) { phim = null; Object.assign(HIEN, DICH); }
  else {
    const q = CANH.find((i) => i.dau).t;    // xe đang ở đúng chỗ trái mẫu khi xe() = 0
    HIEN.bt = HIEN.bp = 0;
    phim = {t0: performance.now(), traiZ: q[2] - K.G_OFF_Z - K.ZC_MIN, traiY: Math.min(362, q[1] - K.G_OFF_Y - K.XC - K.YEND_MIN)};
  }
  veLai(); return !!phim;
}

// ------------------------------------------------------------------ số liệu từ mạch
function capNhat(d) {
  if (phim && d.arm) dien();      // động cơ thật được phép chạy: phải thấy hình thật
  coTin = true; vao = d.in; coTrai = !!d.in[7];
  if (!K) return;
  const kep = (v, a, b) => Math.max(a, Math.min(b, v));
  DICH.z = kep(d.vt.z, -3, 976); DICH.y = kep(d.vt.y, -3, 369);
  if (d.sv >= 0) DICH.phi = phiTheoServo(d.sv);
  const v = 2 * Math.PI / CAU_HINH.XUNG_MOI_VONG;
  DICH.bt = d.el * v * CAU_HINH.ENC_TRAI; DICH.bp = d.er * v * CAU_HINH.ENC_PHAI;
  if (bt0 === null) { Object.assign(HIEN, DICH); bt0 = bp0 = 0; }     // lần đầu: vào thẳng vị trí
  if (!phim) for (const k of ["bt", "bp"]) if (Math.abs(DICH[k] - HIEN[k]) > 30) HIEN[k] = DICH[k];   // xóa bộ đếm: không quay ngược cả đoạn dài
  veLai();
}
function matTinHieu() { if (!coTin) return; coTin = false; vao = null; veLai(); }

// ------------------------------------------------------------------ tải mô hình
(async () => {
  const r = await fetch("/robot3d.bin"); if (!r.ok) throw new Error("máy chủ không có file robot3d.bin.gz");
  const buf = await r.arrayBuffer(), n = new DataView(buf).getUint32(0, true);
  const D = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n))), goc = 4 + n;
  MESH = D.meshes.map((m) => {
    const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Int16Array(buf, goc + m.v[0], m.v[1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.SHORT, true, 6, 0);
    const T = m.i32 ? Uint32Array : Uint16Array;
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new T(buf, goc + m.i[0], m.i[1]), gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    return {vao, n: m.n, type: m.i32 ? gl.UNSIGNED_INT : gl.UNSIGNED_SHORT, o: m.o, h: m.s.map((x) => x * 32767), name: m.name,
      cat: m.cat, trong: m.name === "CAY", col: [1, 3, 5].map((k) => parseInt(m.color.slice(k, k + 2), 16) / 255)};
  });
  D.meshes.forEach((m, k) => { MI[m.name] = k; });
  const CT = [["về gốc Z", 0], ["chặn trên Z", 1], ["về gốc Y", 2], ["chặn Y vươn", 3]];
  for (const it of D.inst) {
    it.mesh = MESH[it.m]; const ten = it.mesh.name;
    if (it.mesh.cat === "canh" && it.g === "0") {
      if (ten === "RAY") { it.ray = true; it.t[0] = -3000; it.sz = 6000; }
      if (ten === "QUA" && !CANH.some((i) => i.dau)) it.dau = true;   // trái cao nhất, dùng khi diễn
      CANH.push(it);
    } else if (ten === "BANH65") { it.banh = it.t[1] > 0 ? 1 : -1; DONG.push(it); }
    else if (it.g === "0") { it.M = maTran(it, [I3, [0, 0, 0]]); TINH.push(it); }
    else {
      if (ten === "QUA") it.kep = true;
      if (ten.startsWith("KW11")) { const c = CT.find(([s]) => it.l.includes(s)); if (c) { it.ct = c[1]; if (ten === "KW11") NHAN.find((q) => q.i === c[1]).it = it; } }
      DONG.push(it);
    }
  }
  K = D.K; bao3d.style.display = "none"; nhin("3D");
})().catch((e) => { console.error(e); bao3d.textContent = "Không tải được mô hình 3D: " + e.message; });

return {capNhat, matTinHieu, dien, nhin, nhanTen(b) { coNhan = b; veLai(); }, dangDien: () => !!phim, HIEN, DICH};
})();
