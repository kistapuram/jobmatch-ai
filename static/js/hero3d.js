/**
 * Hero 3D scene — a stylised figure with job-match cards orbiting them.
 *
 * Everything is built from primitives at runtime: no model files to download,
 * no textures to ship. Three.js comes from a CDN; if that fails the caller
 * shows a static fallback instead.
 */
import * as THREE from 'https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js';

const BRAND = {
  indigo: 0x4f46e5,
  indigoDark: 0x3730a3,
  violet: 0x7c3aed,
  cyan: 0x06b6d4,
  light: 0xc7d2fe,
};

const CARD_LABELS = [
  { title: 'Data Analyst', meta: '94% match' },
  { title: 'Python', meta: 'skill matched' },
  { title: 'Remote', meta: 'preference' },
  { title: 'Resume', meta: 'ATS 94/100' },
  { title: 'SQL', meta: 'skill matched' },
];

/** Draws a job card onto a canvas so it can be used as a texture. */
function makeCardTexture(label) {
  const w = 512;
  const h = 320;
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext('2d');

  const bg = ctx.createLinearGradient(0, 0, w, h);
  bg.addColorStop(0, 'rgba(30, 27, 75, 0.96)');
  bg.addColorStop(1, 'rgba(17, 24, 56, 0.96)');
  ctx.fillStyle = bg;
  roundRect(ctx, 8, 8, w - 16, h - 16, 34);
  ctx.fill();

  ctx.strokeStyle = 'rgba(129, 140, 248, 0.85)';
  ctx.lineWidth = 5;
  roundRect(ctx, 8, 8, w - 16, h - 16, 34);
  ctx.stroke();

  // Accent bar
  const accent = ctx.createLinearGradient(48, 0, 200, 0);
  accent.addColorStop(0, '#818cf8');
  accent.addColorStop(1, '#22d3ee');
  ctx.fillStyle = accent;
  roundRect(ctx, 48, 62, 132, 14, 7);
  ctx.fill();

  ctx.fillStyle = '#ffffff';
  ctx.font = '700 58px system-ui, -apple-system, Segoe UI, sans-serif';
  ctx.fillText(label.title, 48, 176);

  ctx.fillStyle = '#a5b4fc';
  ctx.font = '400 38px system-ui, -apple-system, Segoe UI, sans-serif';
  ctx.fillText(label.meta, 48, 236);

  const texture = new THREE.CanvasTexture(canvas);
  texture.anisotropy = 4;
  return texture;
}

function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function limb(radius, length, material) {
  const mesh = new THREE.Mesh(new THREE.CapsuleGeometry(radius, length, 6, 16), material);
  mesh.castShadow = true;
  return mesh;
}

/** Stylised figure — deliberately abstract rather than a specific person. */
function buildFigure() {
  const figure = new THREE.Group();

  const bodyMat = new THREE.MeshStandardMaterial({
    color: BRAND.indigo, roughness: 0.42, metalness: 0.22,
  });
  const accentMat = new THREE.MeshStandardMaterial({
    color: BRAND.violet, roughness: 0.38, metalness: 0.25,
  });
  const headMat = new THREE.MeshStandardMaterial({
    color: BRAND.light, roughness: 0.3, metalness: 0.1,
  });

  // Head on its own pivot so it can track the pointer
  const headPivot = new THREE.Group();
  headPivot.position.set(0, 1.42, 0);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.34, 32, 32), headMat);
  head.scale.set(1, 1.08, 0.95);
  head.castShadow = true;
  headPivot.add(head);

  const visor = new THREE.Mesh(
    new THREE.TorusGeometry(0.26, 0.035, 12, 40, Math.PI),
    new THREE.MeshStandardMaterial({
      color: BRAND.cyan, emissive: BRAND.cyan, emissiveIntensity: 0.75, roughness: 0.25,
    })
  );
  visor.position.set(0, 0.04, 0.2);
  visor.rotation.set(Math.PI / 2.3, 0, 0);
  headPivot.add(visor);
  figure.add(headPivot);

  const neck = limb(0.09, 0.12, accentMat);
  neck.position.set(0, 1.18, 0);
  figure.add(neck);

  // Torso
  const torso = limb(0.34, 0.52, bodyMat);
  torso.position.set(0, 0.78, 0);
  figure.add(torso);

  const collar = new THREE.Mesh(
    new THREE.TorusGeometry(0.3, 0.05, 12, 32),
    new THREE.MeshStandardMaterial({
      color: BRAND.cyan, emissive: BRAND.cyan, emissiveIntensity: 0.45, roughness: 0.3,
    })
  );
  collar.position.set(0, 1.04, 0);
  collar.rotation.x = Math.PI / 2;
  figure.add(collar);

  const hips = limb(0.26, 0.12, accentMat);
  hips.position.set(0, 0.42, 0);
  figure.add(hips);

  // Arms hang from shoulder pivots so they rotate from the right point
  const arms = {};
  [['left', -1], ['right', 1]].forEach(([side, dir]) => {
    const shoulder = new THREE.Group();
    shoulder.position.set(dir * 0.38, 1.0, 0);
    const upper = limb(0.1, 0.34, bodyMat);
    upper.position.set(0, -0.26, 0);
    shoulder.add(upper);

    const elbow = new THREE.Group();
    elbow.position.set(0, -0.5, 0);
    const fore = limb(0.085, 0.3, accentMat);
    fore.position.set(0, -0.24, 0);
    elbow.add(fore);
    const hand = new THREE.Mesh(new THREE.SphereGeometry(0.1, 20, 20), headMat);
    hand.position.set(0, -0.44, 0);
    elbow.add(hand);

    shoulder.add(elbow);
    shoulder.rotation.z = dir * 0.16;
    figure.add(shoulder);
    arms[side] = { shoulder, elbow };
  });

  // Legs
  [-1, 1].forEach((dir) => {
    const hip = new THREE.Group();
    hip.position.set(dir * 0.16, 0.36, 0);
    const thigh = limb(0.12, 0.3, bodyMat);
    thigh.position.set(0, -0.22, 0);
    hip.add(thigh);
    const shin = limb(0.1, 0.28, accentMat);
    shin.position.set(0, -0.62, 0);
    hip.add(shin);
    const foot = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.08, 0.3), headMat);
    foot.position.set(0, -0.82, 0.07);
    hip.add(foot);
    figure.add(hip);
  });

  return { figure, headPivot, arms, torso };
}

export function initHero3D(container) {
  if (!container) return null;

  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(36, 1, 0.1, 100);
  camera.position.set(0.12, 1.05, 5.9);
  camera.lookAt(0, 0.55, 0);

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  container.appendChild(renderer.domElement);
  renderer.domElement.setAttribute('aria-hidden', 'true');

  // Lighting — cool key, warm-violet rim, cyan bounce
  scene.add(new THREE.AmbientLight(0x8fa3ff, 0.55));
  const key = new THREE.DirectionalLight(0xffffff, 1.5);
  key.position.set(3, 5, 4);
  scene.add(key);
  const rim = new THREE.PointLight(BRAND.violet, 26, 14);
  rim.position.set(-2.6, 2.2, -1.6);
  scene.add(rim);
  const fill = new THREE.PointLight(BRAND.cyan, 16, 12);
  fill.position.set(2.4, 0.6, 2.2);
  scene.add(fill);

  const world = new THREE.Group();
  scene.add(world);

  const { figure, headPivot, arms, torso } = buildFigure();
  world.add(figure);

  // Glowing platform
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(1.05, 0.03, 14, 80),
    new THREE.MeshStandardMaterial({
      color: BRAND.cyan, emissive: BRAND.cyan, emissiveIntensity: 1.1, roughness: 0.2,
    })
  );
  ring.position.y = -0.52;
  ring.rotation.x = Math.PI / 2;
  world.add(ring);

  const ring2 = ring.clone();
  ring2.scale.setScalar(1.28);
  ring2.material = ring.material.clone();
  ring2.material.color.setHex(BRAND.violet);
  ring2.material.emissive.setHex(BRAND.violet);
  ring2.material.emissiveIntensity = 0.6;
  world.add(ring2);

  // Orbiting job cards. They are parented to `world` rather than to a spinning
  // group: the orbit is applied to their position each frame, which leaves the
  // rotation free to copy the camera so the text always faces front.
  const ORBIT_RADIUS = 1.72;
  const cards = CARD_LABELS.map((label, i) => {
    const mat = new THREE.MeshBasicMaterial({
      map: makeCardTexture(label), transparent: true,
    });
    const card = new THREE.Mesh(new THREE.PlaneGeometry(0.92, 0.58), mat);
    card.userData = { angle: (i / CARD_LABELS.length) * Math.PI * 2, drift: i * 1.3 };
    world.add(card);
    return card;
  });

  // Drifting motes
  const moteCount = 90;
  const positions = new Float32Array(moteCount * 3);
  for (let i = 0; i < moteCount; i++) {
    positions[i * 3] = (Math.random() - 0.5) * 7;
    positions[i * 3 + 1] = Math.random() * 4 - 0.6;
    positions[i * 3 + 2] = (Math.random() - 0.5) * 5;
  }
  const moteGeo = new THREE.BufferGeometry();
  moteGeo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  const motes = new THREE.Points(
    moteGeo,
    new THREE.PointsMaterial({ color: BRAND.light, size: 0.035, transparent: true, opacity: 0.55 })
  );
  world.add(motes);

  // Pointer parallax
  const pointer = { x: 0, y: 0, tx: 0, ty: 0 };
  function onPointerMove(e) {
    const rect = container.getBoundingClientRect();
    pointer.tx = ((e.clientX - rect.left) / rect.width - 0.5) * 2;
    pointer.ty = ((e.clientY - rect.top) / rect.height - 0.5) * 2;
  }
  if (!reduceMotion) window.addEventListener('pointermove', onPointerMove, { passive: true });

  function resize() {
    const w = container.clientWidth || 1;
    const h = container.clientHeight || 1;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    // Pull back on narrow canvases so the orbiting cards are not clipped
    camera.position.z = 5.9 * Math.max(1, 1.3 / camera.aspect);
    camera.updateProjectionMatrix();
  }
  resize();
  const observer = new ResizeObserver(resize);
  observer.observe(container);

  const clock = new THREE.Clock();
  let frame = null;
  let running = true;

  function render() {
    const t = clock.getElapsedTime();

    pointer.x += (pointer.tx - pointer.x) * 0.05;
    pointer.y += (pointer.ty - pointer.y) * 0.05;

    // Idle: breathe, bob, sway toward the pointer
    figure.position.y = Math.sin(t * 1.1) * 0.05;
    figure.rotation.y = pointer.x * 0.42 + Math.sin(t * 0.3) * 0.08;
    torso.scale.y = 1 + Math.sin(t * 2.1) * 0.022;
    headPivot.rotation.y = pointer.x * 0.28;
    headPivot.rotation.x = pointer.y * 0.14 + Math.sin(t * 0.9) * 0.02;

    // Right arm waves every few seconds, left arm drifts
    const wavePhase = (t % 6) / 6;
    const waving = wavePhase < 0.42;
    const target = waving ? -2.25 : 0.16;
    arms.right.shoulder.rotation.z += (target - arms.right.shoulder.rotation.z) * 0.06;
    arms.right.elbow.rotation.z = waving ? Math.sin(t * 7) * 0.42 : 0;
    arms.left.shoulder.rotation.z = -0.16 + Math.sin(t * 1.3) * 0.05;

    // Cards orbit the figure and always face the viewer
    cards.forEach((card) => {
      const a = card.userData.angle + t * 0.24;
      const front = Math.sin(a); // +1 nearest the viewer, -1 furthest
      card.position.set(
        Math.cos(a) * ORBIT_RADIUS,
        // Tilted orbit: cards dip low as they swing past the front and rise
        // behind the shoulders, so they never cross the figure's head.
        0.95 - front * 0.5 + Math.sin(t * 0.9 + card.userData.drift) * 0.07,
        front * ORBIT_RADIUS
      );
      card.quaternion.copy(camera.quaternion);
      card.material.opacity = 0.62 + (front + 1) * 0.19;
    });

    ring.rotation.z = t * 0.3;
    ring2.rotation.z = -t * 0.22;
    motes.rotation.y = t * 0.05;

    renderer.render(scene, camera);
    if (running) frame = requestAnimationFrame(render);
  }

  if (reduceMotion) {
    renderer.render(scene, camera);
  } else {
    frame = requestAnimationFrame(render);
  }

  // Stop burning frames when the tab or section isn't visible
  const visibility = new IntersectionObserver((entries) => {
    const visible = entries.some((e) => e.isIntersecting);
    if (visible && !running && !reduceMotion) {
      running = true;
      frame = requestAnimationFrame(render);
    } else if (!visible && running) {
      running = false;
      if (frame) cancelAnimationFrame(frame);
    }
  });
  visibility.observe(container);

  container.classList.add('is-ready');

  return {
    destroy() {
      running = false;
      if (frame) cancelAnimationFrame(frame);
      observer.disconnect();
      visibility.disconnect();
      window.removeEventListener('pointermove', onPointerMove);
      renderer.dispose();
      if (renderer.domElement.parentNode) {
        renderer.domElement.parentNode.removeChild(renderer.domElement);
      }
    },
  };
}
