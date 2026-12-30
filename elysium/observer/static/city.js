import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

// ---------------------------------------------------------------------------
// City Layout & Building Definitions (mapped 1:1 to ActivitySystem locations)
// ---------------------------------------------------------------------------
const BUILDINGS = [
  { id: "plaza", name: "Central Plaza", x: 0, z: 0, w: 12, d: 12, h: 1.2, color: 0x38bdf8, type: "plaza" },
  { id: "home", name: "Residential Quarter", x: -24, z: -22, w: 12, d: 10, h: 8, color: 0xf59e0b, type: "residential" },
  { id: "dining_hall", name: "Dining Hall", x: -22, z: 0, w: 10, d: 8, h: 5, color: 0xf97316, type: "dining" },
  { id: "market", name: "Backend Data Hub", x: -22, z: 22, w: 11, d: 9, h: 4.5, color: 0xeab308, type: "market" },
  { id: "research_lab", name: "Architecture & AI Lab", x: 0, z: -24, w: 11, d: 9, h: 9, color: 0x06b6d4, type: "lab" },
  { id: "observatory", name: "Security Operations", x: 24, z: -24, w: 10, d: 10, h: 10, color: 0x6366f1, type: "observatory" },
  { id: "workshop", name: "Coding Studio", x: 24, z: 0, w: 11, d: 9, h: 6.5, color: 0x64748b, type: "workshop" },
  { id: "construction_site", name: "DevOps Cloud Center", x: 24, z: 24, w: 12, d: 10, h: 7, color: 0xfacc15, type: "construction" },
  { id: "school", name: "Requirements Hub", x: 0, z: 24, w: 12, d: 9, h: 6.5, color: 0x3b82f6, type: "school" },
  { id: "clinic", name: "QA Testing Lab", x: -42, z: -12, w: 10, d: 8, h: 6, color: 0x10b981, type: "clinic" },
  { id: "studio", name: "Game Dev Studio", x: -42, z: 14, w: 9, d: 8, h: 5.5, color: 0xec4899, type: "studio" },
  { id: "library", name: "UI/UX & Docs Library", x: 42, z: -12, w: 10, d: 9, h: 7.5, color: 0x8b5cf6, type: "library" },
  { id: "farm", name: "Server Greenhouse", x: 42, z: 14, w: 12, d: 10, h: 4.2, color: 0x22c55e, type: "farm" },
];

const BUILDING_MAP = Object.fromEntries(BUILDINGS.map((b) => [b.id, b]));

const CITIZEN_COLORS = [
  0x38bdf8, 0xf59e0b, 0x22c55e, 0xec4899, 0xa855f7,
  0x14b8a6, 0xf97316, 0x6366f1, 0xeab308, 0xf43f5e,
];

const FALLBACK_STATE = {
  world: {
    name: "Project Elysium",
    version: "0.5.0",
    world_time: "Year 01 | Month 01 | Day 01 | 10:30:00",
    calendar: { year: 1, month: 1, day: 1, hour: 10, minute: 30, second: 0 },
    time_scale: 60,
    paused: false,
    population: 10,
    maximum_population: 100,
  },
  citizens: [
    { citizen_id: "CIT-0001", name: "Arin", age: 25, occupation: "Software Architect", location: "research_lab", current_activity: "work", activity_remaining_hours: 3.2, life_state: "healthy", status: "alive", biography: "A Software Architect AI agent who designs scalable system architectures, microservices, and clean design patterns.", needs: { energy: 85, hunger: 25, happiness: 82, health: 100, social: 30, comfort: 88 }, personality: { curiosity: 90, creativity: 80, sociability: 50, discipline: 88, confidence: 82, empathy: 65 } },
    { citizen_id: "CIT-0002", name: "Mira", age: 28, occupation: "Software Developer", location: "workshop", current_activity: "work", activity_remaining_hours: 2.8, life_state: "healthy", status: "alive", biography: "A Software Developer AI agent focused on writing clean, efficient code, refactoring, and building features.", needs: { energy: 78, hunger: 32, happiness: 79, health: 100, social: 40, comfort: 80 }, personality: { curiosity: 82, creativity: 85, sociability: 60, discipline: 90, confidence: 80, empathy: 60 } },
    { citizen_id: "CIT-0003", name: "Kiran", age: 32, occupation: "QA Tester", location: "clinic", current_activity: "work", activity_remaining_hours: 3.5, life_state: "healthy", status: "alive", biography: "A QA Tester AI agent dedicated to automated testing, bug hunting, edge cases, and release quality.", needs: { energy: 82, hunger: 28, happiness: 85, health: 100, social: 25, comfort: 90 }, personality: { curiosity: 85, creativity: 65, sociability: 70, discipline: 95, confidence: 75, empathy: 78 } },
    { citizen_id: "CIT-0004", name: "Elena", age: 26, occupation: "Requirements Analyst", location: "school", current_activity: "work", activity_remaining_hours: 2.1, life_state: "healthy", status: "alive", biography: "A Requirements Analyst AI agent who translates user goals into clear specs, user stories, and acceptance criteria.", needs: { energy: 80, hunger: 22, happiness: 88, health: 100, social: 20, comfort: 86 }, personality: { curiosity: 85, creativity: 72, sociability: 92, discipline: 86, confidence: 78, empathy: 95 } },
    { citizen_id: "CIT-0005", name: "Noah", age: 35, occupation: "DevOps Engineer", location: "construction_site", current_activity: "work", activity_remaining_hours: 3.0, life_state: "healthy", status: "alive", biography: "A DevOps Engineer AI agent managing CI/CD pipelines, containers, cloud deployments, and observability.", needs: { energy: 72, hunger: 40, happiness: 76, health: 100, social: 35, comfort: 75 }, personality: { curiosity: 72, creativity: 68, sociability: 55, discipline: 95, confidence: 85, empathy: 62 } },
    { citizen_id: "CIT-0006", name: "Sara", age: 30, occupation: "Cybersecurity Engineer", location: "observatory", current_activity: "work", activity_remaining_hours: 3.6, life_state: "healthy", status: "alive", biography: "A Cybersecurity Engineer AI agent protecting systems via threat modeling, secure coding, and audits.", needs: { energy: 84, hunger: 18, happiness: 90, health: 100, social: 28, comfort: 92 }, personality: { curiosity: 88, creativity: 70, sociability: 68, discipline: 95, confidence: 85, empathy: 80 } },
    { citizen_id: "CIT-0007", name: "Dev", age: 23, occupation: "Game Developer", location: "studio", current_activity: "work", activity_remaining_hours: 1.9, life_state: "healthy", status: "alive", biography: "A Game Developer AI agent crafting gameplay mechanics, 3D shaders, physics, and interactive worlds.", needs: { energy: 76, hunger: 35, happiness: 84, health: 100, social: 32, comfort: 84 }, personality: { curiosity: 86, creativity: 98, sociability: 72, discipline: 70, confidence: 78, empathy: 78 } },
    { citizen_id: "CIT-0008", name: "Lina", age: 29, occupation: "AI/ML Engineer", location: "research_lab", current_activity: "work", activity_remaining_hours: 2.5, life_state: "healthy", status: "alive", biography: "An AI/ML Engineer agent specializing in deep learning, PPO reinforcement learning, and LLM systems.", needs: { energy: 81, hunger: 26, happiness: 83, health: 100, social: 38, comfort: 85 }, personality: { curiosity: 96, creativity: 85, sociability: 58, discipline: 92, confidence: 82, empathy: 70 } },
    { citizen_id: "CIT-0009", name: "Omar", age: 34, occupation: "Backend Engineer", location: "market", current_activity: "work", activity_remaining_hours: 2.4, life_state: "healthy", status: "alive", biography: "A Backend Engineer AI agent building high-throughput APIs, distributed databases, and data pipelines.", needs: { energy: 79, hunger: 30, happiness: 86, health: 100, social: 15, comfort: 82 }, personality: { curiosity: 78, creativity: 74, sociability: 82, discipline: 88, confidence: 88, empathy: 72 } },
    { citizen_id: "CIT-0010", name: "Riya", age: 24, occupation: "Frontend Developer", location: "plaza", current_activity: "socialize", activity_remaining_hours: 0.8, life_state: "healthy", status: "alive", biography: "A Frontend Developer AI agent designing responsive UI/UX interfaces, animations, and web apps.", needs: { energy: 86, hunger: 20, happiness: 89, health: 100, social: 18, comfort: 90 }, personality: { curiosity: 88, creativity: 95, sociability: 78, discipline: 80, confidence: 76, empathy: 88 } },
  ],
};

// ---------------------------------------------------------------------------
// Global Scene & State
// ---------------------------------------------------------------------------
let worldState = null;
let selectedCitizenId = null;
let followSelected = false;
let isLiveConnected = false;

const container = document.getElementById("scene-container");
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0b1528);
scene.fog = new THREE.FogExp2(0x0b1528, 0.0065);

const camera = new THREE.PerspectiveCamera(
  52,
  window.innerWidth / window.innerHeight,
  0.5,
  450
);
camera.position.set(42, 36, 48);

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
container.appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.07;
controls.maxPolarAngle = Math.PI / 2 - 0.05;
controls.minDistance = 12;
controls.maxDistance = 140;
controls.target.set(0, 1, 0);

// Lights
const hemiLight = new THREE.HemisphereLight(0x93c5fd, 0x1e293b, 0.85);
scene.add(hemiLight);

const sunLight = new THREE.DirectionalLight(0xfffbeb, 1.45);
sunLight.position.set(45, 65, 30);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(2048, 2048);
sunLight.shadow.camera.left = -65;
sunLight.shadow.camera.right = 65;
sunLight.shadow.camera.top = 65;
sunLight.shadow.camera.bottom = -65;
scene.add(sunLight);

const moonLight = new THREE.DirectionalLight(0x93c5fd, 0.3);
moonLight.position.set(-45, 50, -30);
scene.add(moonLight);

// Dynamic visual groups
const streetLampBulbs = [];
const buildingWindows = [];
const clickableMeshes = [];
const citizenEntities = new Map();
let plazaCrystal = null;

// Celestial sky system (Sky Dome, Sun, Halo, Moon, Stars)
let skyUniforms = null;
let sunGroup = null;
let sunDiscMat = null;
let sunHaloMat = null;
let moonMesh = null;
let starFieldMat = null;
let targetHourFloat = 10.5;
let displayHourFloat = 10.5;
let hasInitializedSolar = false;

// ---------------------------------------------------------------------------
// Sprite Label Helper (crisp floating labels without external CSS2DRenderer)
// ---------------------------------------------------------------------------
function makeTextSprite(text, bgColor = "rgba(15, 23, 42, 0.82)", textColor = "#f8fafc", scale = 1) {
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d");
  canvas.width = 512;
  canvas.height = 112;

  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = bgColor;
  ctx.strokeStyle = "rgba(56, 189, 248, 0.55)";
  ctx.lineWidth = 4;

  const r = 20;
  ctx.beginPath();
  ctx.moveTo(r + 8, 12);
  ctx.lineTo(canvas.width - r - 8, 12);
  ctx.quadraticCurveTo(canvas.width - 8, 12, canvas.width - 8, 12 + r);
  ctx.lineTo(canvas.width - 8, canvas.height - r - 12);
  ctx.quadraticCurveTo(canvas.width - 8, canvas.height - 12, canvas.width - r - 8, canvas.height - 12);
  ctx.lineTo(r + 8, canvas.height - 12);
  ctx.quadraticCurveTo(8, canvas.height - 12, 8, canvas.height - r - 12);
  ctx.lineTo(8, 12 + r);
  ctx.quadraticCurveTo(8, 12, r + 8, 12);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  ctx.font = "bold 36px Inter, Segoe UI, sans-serif";
  ctx.fillStyle = textColor;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(text, canvas.width / 2, canvas.height / 2);

  const texture = new THREE.CanvasTexture(canvas);
  texture.needsUpdate = true;
  const material = new THREE.SpriteMaterial({ map: texture, transparent: true, depthWrite: false });
  const sprite = new THREE.Sprite(material);
  sprite.scale.set(6.5 * scale, 1.45 * scale, 1);
  return { sprite, canvas, ctx, texture };
}

function updateTextSprite(entry, text, bgColor = "rgba(15, 23, 42, 0.85)", textColor = "#f8fafc") {
  if (entry.lastText === text && entry.lastBg === bgColor) return;
  entry.lastText = text;
  entry.lastBg = bgColor;
  const { ctx, canvas, texture } = entry;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = bgColor;
  ctx.strokeStyle = "rgba(56, 189, 248, 0.6)";
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.roundRect(8, 12, canvas.width - 16, canvas.height - 24, 20);
  ctx.fill();
  ctx.stroke();
  ctx.font = "bold 32px Inter, Segoe UI, sans-serif";
  ctx.fillStyle = textColor;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(text, canvas.width / 2, canvas.height / 2);
  texture.needsUpdate = true;
}

// ---------------------------------------------------------------------------
// Build 3D Environment: Ground, Streets, Sidewalks, Streetlights, Trees
// ---------------------------------------------------------------------------
function buildCityEnvironment() {
  // Base grass terrain
  const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(160, 140),
    new THREE.MeshStandardMaterial({ color: 0x16241d, roughness: 0.95 })
  );
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  scene.add(ground);

  // Subtle city grid lines
  const grid = new THREE.GridHelper(140, 28, 0x1e3a3a, 0x182825);
  grid.position.y = 0.01;
  scene.add(grid);

  const roadMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.85 });
  const sidewalkMat = new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.9 });
  const stripeMat = new THREE.MeshBasicMaterial({ color: 0xe2e8f0 });

  function addRoad(x, z, w, d, horizontal) {
    // Sidewalk base
    const sw = new THREE.Mesh(new THREE.BoxGeometry(w + 1.8, 0.08, d + 1.8), sidewalkMat);
    sw.position.set(x, 0.04, z);
    sw.receiveShadow = true;
    scene.add(sw);

    // Asphalt road
    const rd = new THREE.Mesh(new THREE.BoxGeometry(w, 0.1, d), roadMat);
    rd.position.set(x, 0.055, z);
    rd.receiveShadow = true;
    scene.add(rd);

    // Dashed lane centerlines
    const length = horizontal ? w : d;
    const count = Math.floor(length / 4.5);
    for (let i = 0; i < count; i++) {
      const offset = -length / 2 + 2.25 + i * 4.5;
      const dash = new THREE.Mesh(
        new THREE.BoxGeometry(horizontal ? 2.0 : 0.22, 0.02, horizontal ? 0.22 : 2.0),
        stripeMat
      );
      dash.position.set(horizontal ? x + offset : x, 0.11, horizontal ? z : z + offset);
      scene.add(dash);
    }
  }

  // Main avenues & cross streets connecting all buildings
  addRoad(0, -12, 110, 5.2, true);
  addRoad(0, 12, 110, 5.2, true);
  addRoad(-12, 0, 5.2, 80, false);
  addRoad(12, 0, 5.2, 80, false);
  addRoad(-32, 0, 4.4, 62, false);
  addRoad(32, 0, 4.4, 62, false);

  // Streetlights along main avenues
  const poleMat = new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.7, roughness: 0.3 });
  const lampPositions = [
    [-16, -9.2], [0, -9.2], [16, -9.2], [-16, 9.2], [0, 9.2], [16, 9.2],
    [-9.2, -18], [-9.2, 18], [9.2, -18], [9.2, 18],
    [-29.5, -16], [-29.5, 16], [29.5, -16], [29.5, 16],
  ];

  lampPositions.forEach(([lx, lz]) => {
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.14, 3.8, 8), poleMat);
    pole.position.set(lx, 1.9, lz);
    pole.castShadow = true;
    scene.add(pole);

    const bulbMat = new THREE.MeshStandardMaterial({
      color: 0xfef08a,
      emissive: 0xfbbf24,
      emissiveIntensity: 0.6,
    });
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.28, 10, 10), bulbMat);
    bulb.position.set(lx, 3.9, lz);
    scene.add(bulb);
    streetLampBulbs.push(bulbMat);
  });

  // Decorative trees in park corners & roadside
  const treePositions = [
    [-6, -6], [6, -6], [-6, 6], [6, 6],
    [-18, -17], [-28, -10], [18, -17], [28, -10],
    [-18, 17], [18, 17], [-36, -4], [36, 4],
    [-16, -30], [16, -30], [-16, 30], [16, 30],
  ];

  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x78350f, roughness: 0.9 });
  const leafMat = new THREE.MeshStandardMaterial({ color: 0x15803d, roughness: 0.8 });

  treePositions.forEach(([tx, tz]) => {
    const group = new THREE.Group();
    const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.3, 1.5, 7), trunkMat);
    trunk.position.y = 0.75;
    trunk.castShadow = true;
    group.add(trunk);

    const cone1 = new THREE.Mesh(new THREE.ConeGeometry(1.4, 2.4, 8), leafMat);
    cone1.position.y = 2.4;
    cone1.castShadow = true;
    group.add(cone1);

    const cone2 = new THREE.Mesh(new THREE.ConeGeometry(1.05, 1.8, 8), leafMat);
    cone2.position.y = 3.5;
    cone2.castShadow = true;
    group.add(cone2);

    group.position.set(tx, 0, tz);
    scene.add(group);
  });
}

// ---------------------------------------------------------------------------
// Build 13 Distinct City Buildings
// ---------------------------------------------------------------------------
function addWindowsToBox(parent, w, h, d, color = 0xfef08a) {
  const winMat = new THREE.MeshStandardMaterial({
    color,
    emissive: color,
    emissiveIntensity: 0.35,
  });
  buildingWindows.push(winMat);

  const floors = Math.max(1, Math.floor(h / 2.2));
  const cols = Math.max(2, Math.floor(w / 2.6));
  for (let f = 0; f < floors; f++) {
    const wy = 1.3 + f * 2.0;
    if (wy > h - 0.8) break;
    for (let c = 0; c < cols; c++) {
      const wx = -w / 2 + 1.4 + c * ((w - 2.8) / Math.max(1, cols - 1));
      const frontWin = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 1.0), winMat);
      frontWin.position.set(wx, wy, d / 2 + 0.02);
      parent.add(frontWin);

      const backWin = frontWin.clone();
      backWin.position.z = -d / 2 - 0.02;
      backWin.rotation.y = Math.PI;
      parent.add(backWin);
    }
  }
}

function buildBuildings() {
  BUILDINGS.forEach((b) => {
    const group = new THREE.Group();
    group.position.set(b.x, 0, b.z);

    if (b.type === "plaza") {
      // Circular stone plaza & glowing cyan monument
      const disc = new THREE.Mesh(
        new THREE.CylinderGeometry(7.2, 7.5, 0.25, 32),
        new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.7 })
      );
      disc.position.y = 0.125;
      disc.receiveShadow = true;
      disc.userData = { buildingId: b.id };
      clickableMeshes.push(disc);
      group.add(disc);

      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(4.2, 0.18, 12, 40),
        new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x0284c7, emissiveIntensity: 0.6 })
      );
      ring.rotation.x = Math.PI / 2;
      ring.position.y = 0.3;
      group.add(ring);

      plazaCrystal = new THREE.Mesh(
        new THREE.OctahedronGeometry(1.15, 0),
        new THREE.MeshStandardMaterial({ color: 0x67e8f9, emissive: 0x06b6d4, emissiveIntensity: 0.9, metalness: 0.3, roughness: 0.2 })
      );
      plazaCrystal.position.y = 2.6;
      plazaCrystal.castShadow = true;
      group.add(plazaCrystal);
    } else {
      // Main building body
      const bodyMat = new THREE.MeshStandardMaterial({ color: b.color, roughness: 0.65, metalness: 0.1 });
      const body = new THREE.Mesh(new THREE.BoxGeometry(b.w, b.h, b.d), bodyMat);
      body.position.y = b.h / 2;
      body.castShadow = true;
      body.receiveShadow = true;
      body.userData = { buildingId: b.id };
      clickableMeshes.push(body);
      group.add(body);

      addWindowsToBox(group, b.w, b.h, b.d);

      // Architectural accents per building type
      if (b.type === "observatory") {
        const dome = new THREE.Mesh(
          new THREE.SphereGeometry(b.w * 0.42, 20, 14, 0, Math.PI * 2, 0, Math.PI / 2),
          new THREE.MeshStandardMaterial({ color: 0xe2e8f0, metalness: 0.5, roughness: 0.3 })
        );
        dome.position.y = b.h;
        group.add(dome);
      } else if (b.type === "farm") {
        const glassRoof = new THREE.Mesh(
          new THREE.CylinderGeometry(b.d * 0.45, b.d * 0.45, b.w * 0.9, 14, 1, false, 0, Math.PI),
          new THREE.MeshStandardMaterial({ color: 0x86efac, transparent: true, opacity: 0.55 })
        );
        glassRoof.rotation.z = Math.PI / 2;
        glassRoof.position.y = b.h;
        group.add(glassRoof);
      } else if (b.type === "construction") {
        // Crane mast & boom
        const craneMat = new THREE.MeshStandardMaterial({ color: 0xfacc15, metalness: 0.4 });
        const mast = new THREE.Mesh(new THREE.BoxGeometry(0.6, 7, 0.6), craneMat);
        mast.position.set(b.w / 2 - 1.2, b.h + 3.5, 0);
        group.add(mast);
        const boom = new THREE.Mesh(new THREE.BoxGeometry(8, 0.5, 0.5), craneMat);
        boom.position.set(b.w / 2 - 3.5, b.h + 6.8, 0);
        group.add(boom);
      } else if (b.type === "clinic") {
        const crossMat = new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0x34d399, emissiveIntensity: 0.6 });
        const vBar = new THREE.Mesh(new THREE.BoxGeometry(0.6, 2.2, 0.3), crossMat);
        vBar.position.set(0, b.h + 1.2, b.d / 2 - 0.5);
        const hBar = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.6, 0.3), crossMat);
        hBar.position.set(0, b.h + 1.2, b.d / 2 - 0.5);
        group.add(vBar, hBar);
      } else if (b.type === "lab") {
        const dish = new THREE.Mesh(new THREE.ConeGeometry(1.5, 1.2, 14), new THREE.MeshStandardMaterial({ color: 0x67e8f9 }));
        dish.position.set(0, b.h + 0.8, 0);
        dish.rotation.x = Math.PI;
        group.add(dish);
      } else {
        // Pitched or stepped roof trim
        const trim = new THREE.Mesh(
          new THREE.BoxGeometry(b.w + 0.4, 0.45, b.d + 0.4),
          new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.5 })
        );
        trim.position.y = b.h + 0.22;
        group.add(trim);
      }
    }

    const label = makeTextSprite(b.name, "rgba(15, 23, 42, 0.78)", "#e2e8f0", 1.05);
    label.sprite.position.set(0, (b.h || 2) + 3.0, 0);
    group.add(label.sprite);

    scene.add(group);
  });
}

// ---------------------------------------------------------------------------
// Road Network Graph for Street-Aware Citizen Walking
// ---------------------------------------------------------------------------
const ROAD_NODES = {
  n_nw: { x: -32, z: -12 },
  n_w1: { x: -12, z: -12 },
  n_e1: { x: 12, z: -12 },
  n_ne: { x: 32, z: -12 },
  n_sw: { x: -32, z: 12 },
  n_w2: { x: -12, z: 12 },
  n_e2: { x: 12, z: 12 },
  n_se: { x: 32, z: 12 },
  n_n1: { x: -12, z: -24 },
  n_n2: { x: 12, z: -24 },
  n_s1: { x: -12, z: 24 },
  n_s2: { x: 12, z: 24 },
  n_plaza_w: { x: -12, z: 0 },
  n_plaza_e: { x: 12, z: 0 },
};

const ROAD_EDGES = {
  n_nw: ["n_w1", "n_sw"],
  n_w1: ["n_nw", "n_e1", "n_n1", "n_plaza_w"],
  n_e1: ["n_w1", "n_ne", "n_n2", "n_plaza_e"],
  n_ne: ["n_e1", "n_se"],
  n_sw: ["n_nw", "n_w2"],
  n_w2: ["n_sw", "n_e2", "n_s1", "n_plaza_w"],
  n_e2: ["n_w2", "n_se", "n_s2", "n_plaza_e"],
  n_se: ["n_ne", "n_e2"],
  n_n1: ["n_w1", "n_n2"],
  n_n2: ["n_e1", "n_n1"],
  n_s1: ["n_w2", "n_s2"],
  n_s2: ["n_e2", "n_s1"],
  n_plaza_w: ["n_w1", "n_w2", "n_plaza_e"],
  n_plaza_e: ["n_e1", "n_e2", "n_plaza_w"],
};

function nearestRoadNode(pos) {
  let best = "n_plaza_w";
  let bestDist = Infinity;
  for (const [id, node] of Object.entries(ROAD_NODES)) {
    const d = Math.hypot(pos.x - node.x, pos.z - node.z);
    if (d < bestDist) {
      bestDist = d;
      best = id;
    }
  }
  return best;
}

function findStreetPath(startPos, endPos) {
  const directDist = startPos.distanceTo(endPos);
  if (directDist < 10) return [endPos.clone()];

  const startNode = nearestRoadNode(startPos);
  const endNode = nearestRoadNode(endPos);

  const queue = [[startNode]];
  const visited = new Set([startNode]);
  let nodePath = [startNode];

  while (queue.length > 0) {
    const path = queue.shift();
    const curr = path[path.length - 1];
    if (curr === endNode) {
      nodePath = path;
      break;
    }
    for (const nxt of ROAD_EDGES[curr] || []) {
      if (!visited.has(nxt)) {
        visited.add(nxt);
        queue.push([...path, nxt]);
      }
    }
  }

  const waypoints = nodePath.map((id) => new THREE.Vector3(ROAD_NODES[id].x, 0, ROAD_NODES[id].z));
  waypoints.push(endPos.clone());
  return waypoints;
}

// ---------------------------------------------------------------------------
// 3D Citizen Avatars
// ---------------------------------------------------------------------------
function getCitizenTargetPosition(citizen, index) {
  const b = BUILDING_MAP[citizen.location] || BUILDING_MAP["home"];
  const angle = ((index % 10) / 10) * Math.PI * 2;
  const radius = b.type === "plaza" ? 3.5 : Math.max(b.w, b.d) * 0.5 + 2.2;
  return new THREE.Vector3(
    b.x + Math.cos(angle) * radius,
    0,
    b.z + Math.sin(angle) * radius
  );
}

function createCitizenMesh(citizen, index) {
  const color = CITIZEN_COLORS[index % CITIZEN_COLORS.length];
  const group = new THREE.Group();

  // Selection/status ground ring
  const ringMat = new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide, transparent: true, opacity: 0.7 });
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.65, 0.9, 24), ringMat);
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.12;
  group.add(ring);

  // Articulated body pivot (allows reclining for sleep, leaning for work)
  const bodyPivot = new THREE.Group();
  group.add(bodyPivot);

  // Legs
  const legMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.7 });
  const leftLeg = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.85, 0.26), legMat);
  leftLeg.position.set(-0.2, 0.425, 0);
  const rightLeg = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.85, 0.26), legMat);
  rightLeg.position.set(0.2, 0.425, 0);
  bodyPivot.add(leftLeg, rightLeg);

  // Torso
  const torso = new THREE.Mesh(
    new THREE.BoxGeometry(0.82, 1.05, 0.46),
    new THREE.MeshStandardMaterial({ color, roughness: 0.45 })
  );
  torso.position.y = 1.38;
  torso.castShadow = true;
  torso.userData = { citizenId: citizen.citizen_id };
  clickableMeshes.push(torso);
  bodyPivot.add(torso);

  // Arms
  const armMat = new THREE.MeshStandardMaterial({ color, roughness: 0.55 });
  const leftArm = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.82, 0.24), armMat);
  leftArm.position.set(-0.56, 1.38, 0);
  leftArm.castShadow = true;
  const rightArm = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.82, 0.24), armMat);
  rightArm.position.set(0.56, 1.38, 0);
  rightArm.castShadow = true;
  bodyPivot.add(leftArm, rightArm);

  // Head
  const head = new THREE.Mesh(
    new THREE.SphereGeometry(0.38, 16, 16),
    new THREE.MeshStandardMaterial({ color: 0xfde68a, roughness: 0.5 })
  );
  head.position.y = 2.28;
  head.castShadow = true;
  head.userData = { citizenId: citizen.citizen_id };
  clickableMeshes.push(head);
  bodyPivot.add(head);

  const label = makeTextSprite(`${citizen.name} • ${citizen.current_activity}`, "rgba(15, 23, 42, 0.88)", "#f8fafc", 0.85);
  label.sprite.position.set(0, 3.35, 0);
  group.add(label.sprite);

  const startPos = getCitizenTargetPosition(citizen, index);
  group.position.copy(startPos);
  scene.add(group);

  return {
    group,
    bodyPivot,
    leftLeg,
    rightLeg,
    leftArm,
    rightArm,
    ring,
    ringMat,
    label,
    targetPos: startPos.clone(),
    waypoints: [],
    lastLocation: citizen.location,
    citizen,
    index,
  };
}

function syncCitizens3D(citizens) {
  citizens.forEach((citizen, index) => {
    let entity = citizenEntities.get(citizen.citizen_id);
    if (!entity) {
      entity = createCitizenMesh(citizen, index);
      citizenEntities.set(citizen.citizen_id, entity);
    }
    entity.citizen = citizen;
    const nextTarget = getCitizenTargetPosition(citizen, index);
    if (entity.lastLocation !== citizen.location || entity.targetPos.distanceTo(nextTarget) > 0.5) {
      entity.lastLocation = citizen.location;
      entity.targetPos = nextTarget;
      entity.waypoints = findStreetPath(entity.group.position, nextTarget);
    }

    const activeSpeech = speechBubbles.get(citizen.citizen_id);
    const hasBubble = activeSpeech && activeSpeech.expiresAt > performance.now();
    const badgeText = hasBubble
      ? `💬 ${activeSpeech.text}`
      : citizen.current_activity === "sleep"
      ? `${citizen.name} (sleeping Zzz)`
      : `${citizen.name} (${citizen.current_activity})`;
    const isSelected = citizen.citizen_id === selectedCitizenId;
    const bg = hasBubble
      ? "rgba(14, 116, 144, 0.96)"
      : isSelected
      ? "rgba(14, 165, 233, 0.9)"
      : "rgba(15, 23, 42, 0.85)";
    updateTextSprite(entity.label, badgeText, bg);

    if (citizen.status !== "alive") {
      entity.ringMat.color.setHex(0xef4444);
    } else if (isSelected) {
      entity.ringMat.color.setHex(0x38bdf8);
    } else {
      entity.ringMat.color.setHex(CITIZEN_COLORS[index % CITIZEN_COLORS.length]);
    }
  });
}

// ---------------------------------------------------------------------------
// Celestial System: Gradient Sky Dome, Sun, Moon & Twinkling Starfield
// ---------------------------------------------------------------------------
function buildCelestialSystem() {
  skyUniforms = {
    topColor: { value: new THREE.Color(0x0b1528) },
    horizonColor: { value: new THREE.Color(0x1e3a5f) },
    sunDir: { value: new THREE.Vector3(0.4, 0.7, 0.3).normalize() },
    sunGlowColor: { value: new THREE.Color(0xfb923c) },
    sunGlowStrength: { value: 0.35 },
  };

  const skyGeo = new THREE.SphereGeometry(240, 32, 24);
  const skyMat = new THREE.ShaderMaterial({
    uniforms: skyUniforms,
    side: THREE.BackSide,
    depthWrite: false,
    vertexShader: `
      varying vec3 vWorldPosition;
      void main() {
        vec4 worldPosition = modelMatrix * vec4(position, 1.0);
        vWorldPosition = worldPosition.xyz;
        gl_Position = projectionMatrix * viewMatrix * worldPosition;
      }
    `,
    fragmentShader: `
      uniform vec3 topColor;
      uniform vec3 horizonColor;
      uniform vec3 sunDir;
      uniform vec3 sunGlowColor;
      uniform float sunGlowStrength;
      varying vec3 vWorldPosition;
      void main() {
        vec3 dir = normalize(vWorldPosition);
        float h = clamp(dir.y, 0.0, 1.0);
        vec3 sky = mix(horizonColor, topColor, pow(h, 0.55));
        float sunAlignment = max(dot(dir, normalize(sunDir)), 0.0);
        float glow = pow(sunAlignment, 10.0) * sunGlowStrength;
        sky += sunGlowColor * glow;
        gl_FragColor = vec4(sky, 1.0);
      }
    `,
  });
  const skyDome = new THREE.Mesh(skyGeo, skyMat);
  scene.add(skyDome);

  // Starfield inside sky dome
  const starCount = 700;
  const starPos = new Float32Array(starCount * 3);
  for (let i = 0; i < starCount; i++) {
    const theta = Math.random() * Math.PI * 2;
    const phi = Math.acos(0.15 + Math.random() * 0.85); // upper hemisphere
    const r = 215;
    starPos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
    starPos[i * 3 + 1] = r * Math.cos(phi);
    starPos[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
  }
  const starGeo = new THREE.BufferGeometry();
  starGeo.setAttribute("position", new THREE.BufferAttribute(starPos, 3));
  starFieldMat = new THREE.PointsMaterial({
    color: 0xe2e8f0,
    size: 1.15,
    transparent: true,
    opacity: 0.0,
    depthWrite: false,
  });
  scene.add(new THREE.Points(starGeo, starFieldMat));

  // Visible Sun disc & soft atmospheric halo
  sunGroup = new THREE.Group();
  sunDiscMat = new THREE.MeshBasicMaterial({ color: 0xfef08a });
  const sunDisc = new THREE.Mesh(new THREE.SphereGeometry(6.2, 24, 24), sunDiscMat);
  sunGroup.add(sunDisc);

  sunHaloMat = new THREE.MeshBasicMaterial({
    color: 0xfb923c,
    transparent: true,
    opacity: 0.32,
    depthWrite: false,
  });
  const sunHalo = new THREE.Mesh(new THREE.SphereGeometry(10.5, 24, 24), sunHaloMat);
  sunGroup.add(sunHalo);
  scene.add(sunGroup);

  // Visible Moon disc
  moonMesh = new THREE.Mesh(
    new THREE.SphereGeometry(4.4, 20, 20),
    new THREE.MeshBasicMaterial({ color: 0xe2e8f0 })
  );
  scene.add(moonMesh);
}

function getSolarPhase(hourFloat) {
  if (hourFloat >= 5.5 && hourFloat < 7.75) {
    return { label: "SUNRISE", cls: "badge-sunrise" };
  }
  if (hourFloat >= 7.75 && hourFloat < 17.0) {
    return { label: "DAYLIGHT", cls: "badge-day" };
  }
  if (hourFloat >= 17.0 && hourFloat < 19.5) {
    return { label: "SUNSET", cls: "badge-sunset" };
  }
  return { label: "NIGHT", cls: "badge-night" };
}

// ---------------------------------------------------------------------------
// Day/Night & Sunrise/Sunset Atmosphere System
// ---------------------------------------------------------------------------
function updateAtmosphere(calendar) {
  if (!calendar) return;
  targetHourFloat = calendar.hour + calendar.minute / 60 + (calendar.second || 0) / 3600;
  if (!hasInitializedSolar) {
    displayHourFloat = targetHourFloat;
    hasInitializedSolar = true;
    applySolarAtmosphere(displayHourFloat);
  }
}

function applySolarAtmosphere(hourFloat) {
  // Sun rises in the East (+X) around 06:00, peaks at ~12:00, sets in the West (-X) around 18:00
  const sunAngle = ((hourFloat - 6.0) / 24.0) * Math.PI * 2;
  const sunElev = Math.sin(sunAngle); // +1 noon, 0 at 06:00 & 18:00, -1 midnight
  const sunCos = Math.cos(sunAngle);

  const orbitR = 165;
  const sunX = sunCos * orbitR;
  const sunY = sunElev * orbitR;
  const sunZ = 42;

  if (sunGroup) {
    sunGroup.position.set(sunX, sunY, sunZ);
    sunGroup.visible = sunY > -16;
  }

  // Moon sits 180 degrees opposite the Sun
  const moonX = -sunX;
  const moonY = -sunY;
  const moonZ = -sunZ;
  if (moonMesh) {
    moonMesh.position.set(moonX, moonY, moonZ);
    moonMesh.visible = moonY > -14;
  }

  // Palette keyframes based on solar elevation
  const cNightTop = new THREE.Color(0x040814);
  const cNightHoriz = new THREE.Color(0x0f172a);

  const cDawnTop = new THREE.Color(0x1e2959);
  const cDawnHoriz = new THREE.Color(0xf97316); // warm sunrise orange

  const cDayTop = new THREE.Color(0x1d4ed8);
  const cDayHoriz = new THREE.Color(0x7dd3fc);

  const cDuskTop = new THREE.Color(0x311042);
  const cDuskHoriz = new THREE.Color(0xe11d48); // dramatic sunset crimson-amber

  const isMorningHalf = hourFloat < 12.0;
  const goldenHoriz = isMorningHalf ? cDawnHoriz : cDuskHoriz;
  const goldenTop = isMorningHalf ? cDawnTop : cDuskTop;

  const topColor = new THREE.Color();
  const horizonColor = new THREE.Color();
  let sunGlowStrength = 0.0;

  if (sunElev < -0.18) {
    topColor.copy(cNightTop);
    horizonColor.copy(cNightHoriz);
  } else if (sunElev < 0.12) {
    // Twilight / Sunrise / Sunset horizon band (-0.18 .. +0.12)
    const t = (sunElev + 0.18) / 0.30;
    topColor.copy(cNightTop).lerp(goldenTop, t);
    horizonColor.copy(cNightHoriz).lerp(goldenHoriz, t);
    sunGlowStrength = 0.55 * t + 0.15;
  } else if (sunElev < 0.45) {
    // Golden hour transitioning into full daylight (+0.12 .. +0.45)
    const t = (sunElev - 0.12) / 0.33;
    topColor.copy(goldenTop).lerp(cDayTop, t);
    horizonColor.copy(goldenHoriz).lerp(cDayHoriz, t);
    sunGlowStrength = 0.7 - 0.5 * t;
  } else {
    topColor.copy(cDayTop);
    horizonColor.copy(cDayHoriz);
    sunGlowStrength = 0.18;
  }

  if (skyUniforms) {
    skyUniforms.topColor.value.copy(topColor);
    skyUniforms.horizonColor.value.copy(horizonColor);
    skyUniforms.sunDir.value.set(sunX, sunY, sunZ).normalize();
    skyUniforms.sunGlowColor.value.copy(isMorningHalf ? new THREE.Color(0xfdba74) : new THREE.Color(0xf97316));
    skyUniforms.sunGlowStrength.value = sunGlowStrength;
  }

  scene.background.copy(horizonColor);
  scene.fog.color.copy(horizonColor.clone().lerp(topColor, 0.35));

  // Sun disc color & directional light
  const horizonWarmth = Math.max(0, 1 - Math.abs(sunElev) / 0.4);
  const sunWarmColor = new THREE.Color(isMorningHalf ? 0xfdba74 : 0xfb7185);
  const sunNoonColor = new THREE.Color(0xfffbeb);
  const activeSunColor = sunNoonColor.clone().lerp(sunWarmColor, horizonWarmth);

  if (sunDiscMat && sunHaloMat) {
    sunDiscMat.color.copy(activeSunColor);
    sunHaloMat.color.copy(isMorningHalf ? new THREE.Color(0xf59e0b) : new THREE.Color(0xf43f5e));
    sunHaloMat.opacity = 0.2 + horizonWarmth * 0.35;
  }

  const dayFactor = Math.max(0, Math.min(1, (sunElev + 0.1) / 0.65));
  sunLight.color.copy(activeSunColor);
  sunLight.intensity = dayFactor * 1.65;
  sunLight.position.set(
    sunCos * 65,
    Math.max(8, sunElev * 75),
    26
  );
  sunLight.castShadow = sunElev > -0.05;

  // Moonlight takes over smoothly at night
  const nightFactor = Math.max(0, Math.min(1, (-sunElev + 0.05) / 0.45));
  moonLight.intensity = nightFactor * 0.45;
  moonLight.position.set(-sunCos * 55, Math.max(12, -sunElev * 60), -26);

  hemiLight.intensity = 0.35 + dayFactor * 0.7;
  hemiLight.color.copy(new THREE.Color(0x334155).lerp(new THREE.Color(0x93c5fd), dayFactor));

  // Stars & city lights
  if (starFieldMat) {
    starFieldMat.opacity = nightFactor * 0.9;
  }

  const cityLightsOn = sunElev < 0.08 ? 1.0 : Math.max(0, 1 - (sunElev - 0.08) / 0.15);
  const lampIntensity = 0.12 + cityLightsOn * 1.45;
  streetLampBulbs.forEach((m) => (m.emissiveIntensity = lampIntensity));
  const winIntensity = 0.14 + cityLightsOn * 0.75;
  buildingWindows.forEach((m) => (m.emissiveIntensity = winIntensity));

  // Keep HUD Solar Phase badge synced to displayed hour
  const phase = getSolarPhase(hourFloat);
  const badge = document.getElementById("solar-phase");
  if (badge) {
    badge.textContent = phase.label;
    badge.className = `badge ${phase.cls}`;
  }
}

// ---------------------------------------------------------------------------
// HUD Rendering & Interaction
// ---------------------------------------------------------------------------
function needBarColor(name, value) {
  const highIsBad = name === "hunger" || name === "social";
  const goodScore = highIsBad ? 100 - value : value;
  if (goodScore >= 60) return "#22c55e";
  if (goodScore >= 30) return "#f59e0b";
  return "#ef4444";
}

function renderHUD(state) {
  const { world, citizens } = state;

  document.getElementById("world-time").textContent = world.world_time;
  document.getElementById("population").textContent = `${world.population} / ${world.maximum_population}`;

  const statusBadge = document.getElementById("sim-status");
  statusBadge.textContent = world.paused ? "PAUSED" : "RUNNING";
  statusBadge.className = `badge ${world.paused ? "badge-paused" : "badge-running"}`;

  const pauseBtn = document.getElementById("btn-toggle-pause");
  pauseBtn.textContent = world.paused ? "Resume" : "Pause";

  const speedSel = document.getElementById("speed-select");
  const speedStr = String(Math.round(world.time_scale));
  if ([...speedSel.options].some((o) => o.value === speedStr)) {
    speedSel.value = speedStr;
  }

  document.getElementById("roster-count").textContent = String(citizens.length);

  const listEl = document.getElementById("citizen-list");
  listEl.innerHTML = "";
  citizens.forEach((c) => {
    const card = document.createElement("div");
    card.className = `citizen-card ${c.citizen_id === selectedCitizenId ? "active" : ""}`;
    card.innerHTML = `
      <div class="citizen-card-top">
        <span>${c.name}</span>
        <span class="badge badge-${c.life_state}">${c.life_state}</span>
      </div>
      <div class="citizen-card-sub">
        <span>${c.occupation} • ${c.current_activity}</span>
        <span class="tag-loc">${c.location}</span>
      </div>
    `;
    card.addEventListener("click", () => selectCitizen(c.citizen_id, true));
    listEl.appendChild(card);
  });

  if (!selectedCitizenId && citizens.length > 0) {
    selectedCitizenId = citizens[0].citizen_id;
  }

  const mindFeedEl = document.getElementById("mind-feed");
  if (mindFeedEl) {
    mindFeedEl.innerHTML = "";
    const directChats = state.chat_feed || [];
    if (directChats.length > 0) {
      const chHdr = document.createElement("div");
      chHdr.className = "section-title";
      chHdr.textContent = "Your Conversations";
      mindFeedEl.appendChild(chHdr);
      directChats.slice(0, 4).forEach((ch) => {
        const chCard = document.createElement("div");
        chCard.className = "mind-card";
        chCard.innerHTML = `
          <div class="mind-card-top">
            <span>You ↔ ${escapeHtml(ch.citizen_name)}</span>
            <span class="pill">${escapeHtml(ch.mood || ch.source || "chat")}</span>
          </div>
          <div class="mind-card-thought">You: "${escapeHtml(ch.message)}"</div>
          <div class="mind-card-thought">${escapeHtml(ch.citizen_name)}: "${escapeHtml(ch.reply)}"</div>
        `;
        chCard.addEventListener("click", () => selectCitizen(ch.citizen_id, true));
        mindFeedEl.appendChild(chCard);
      });
    }
    const convos = state.social_feed || [];
    if (convos.length > 0) {
      const hdr = document.createElement("div");
      hdr.className = "section-title";
      hdr.textContent = "Recent Conversations";
      mindFeedEl.appendChild(hdr);
      convos.slice(0, 4).forEach((cv) => {
        const cCard = document.createElement("div");
        cCard.className = "mind-card";
        cCard.innerHTML = `
          <div class="mind-card-top">
            <span>${cv.speaker_a} ↔ ${cv.speaker_b}</span>
            <span class="pill">${cv.location}</span>
          </div>
          <div class="mind-card-thought">"${cv.line_a}"</div>
          <div class="mind-card-thought">"${cv.line_b}"</div>
          ${cv.shared_knowledge ? `<div class="thought-plan">Shared knowledge: ${cv.shared_knowledge}</div>` : ""}
        `;
        mindFeedEl.appendChild(cCard);
      });
    }

    const thHdr = document.createElement("div");
    thHdr.className = "section-title";
    thHdr.textContent = "Citizen Minds";
    mindFeedEl.appendChild(thHdr);

    citizens.forEach((c) => {
      const mCard = document.createElement("div");
      mCard.className = "mind-card";
      mCard.innerHTML = `
        <div class="mind-card-top">
          <span>${c.name} • ${c.current_activity}</span>
          <span class="pill">${(c.decision_source || "heuristic").toUpperCase()}</span>
        </div>
        <div class="mind-card-thought">"${c.current_thought || "Thinking..."}"</div>
      `;
      mCard.addEventListener("click", () => selectCitizen(c.citizen_id, true));
      mindFeedEl.appendChild(mCard);
    });
  }

  const selected = citizens.find((c) => c.citizen_id === selectedCitizenId);
  renderInspector(selected);
  updateAtmosphere(world.calendar);
}

function renderInspector(citizen) {
  const body = document.getElementById("inspector-body");
  if (!citizen) {
    body.classList.add("hidden");
    return;
  }
  body.classList.remove("hidden");

  document.getElementById("insp-name").textContent = citizen.name;
  document.getElementById("insp-meta").textContent = `${citizen.occupation} • ${citizen.status}`;
  const lifeBadge = document.getElementById("insp-life-badge");
  lifeBadge.textContent = citizen.life_state;
  lifeBadge.className = `badge badge-${citizen.life_state}`;

  document.getElementById("insp-id").textContent = citizen.citizen_id;
  document.getElementById("insp-age").textContent = String(citizen.age);
  document.getElementById("insp-location").textContent = citizen.location;
  document.getElementById("insp-activity").textContent = `${citizen.current_activity} (${citizen.activity_remaining_hours.toFixed(1)}h)`;
  document.getElementById("insp-bio").textContent = citizen.biography;
  document.getElementById("insp-source").textContent = (citizen.decision_source || "heuristic").toUpperCase();
  document.getElementById("insp-goal").textContent = citizen.current_goal || "Maintain daily balance";
  document.getElementById("insp-thought").textContent = `"${citizen.current_thought || "Taking in the day in Project Elysium."}"`;
  const planSteps = citizen.planned_next || [];
  const planEl = document.getElementById("insp-plan");
  if (planEl) {
    planEl.textContent = planSteps.length > 0 ? `Next Plan: ${planSteps.join(" → ")}` : "Next Plan: Adaptive";
  }

  renderChatLog(citizen);

  const needsEl = document.getElementById("insp-needs");
  needsEl.innerHTML = "";
  Object.entries(citizen.needs).forEach(([key, val]) => {
    const row = document.createElement("div");
    row.className = "bar-row";
    const color = needBarColor(key, val);
    row.innerHTML = `
      <div class="bar-label"><span>${key.toUpperCase()}</span><span>${val.toFixed(1)}</span></div>
      <div class="bar-track"><div class="bar-fill" style="width:${Math.min(100, Math.max(0, val))}%; background:${color};"></div></div>
    `;
    needsEl.appendChild(row);
  });

  const persEl = document.getElementById("insp-personality");
  persEl.innerHTML = "";
  Object.entries(citizen.personality).forEach(([key, val]) => {
    const row = document.createElement("div");
    row.className = "bar-row";
    row.innerHTML = `
      <div class="bar-label"><span>${key}</span><span>${val}</span></div>
      <div class="bar-track"><div class="bar-fill" style="width:${val}%; background:#38bdf8;"></div></div>
    `;
    persEl.appendChild(row);
  });

  const learning = citizen.learning || {};
  const ppo = learning.ppo || {};
  const rlStatsEl = document.getElementById("insp-rl-stats");
  const rlEpsEl = document.getElementById("insp-rl-eps");
  if (rlStatsEl && rlEpsEl) {
    const avg = typeof learning.avg_reward === "number" ? learning.avg_reward.toFixed(3) : "0.000";
    const algo = learning.algorithm || "PPO";
    const ent = typeof ppo.entropy === "number" ? ppo.entropy.toFixed(2) : "0.00";
    const clip = typeof ppo.clip_fraction === "number" ? ppo.clip_fraction.toFixed(2) : "0.00";
    rlStatsEl.textContent = `${algo} • ${learning.episodes || 0} ep • R ${avg} • H ${ent} • Clip ${clip}`;
    rlEpsEl.textContent = `${ppo.updates || 0} upd`;
  }

  const dp = learning.domain_progress || {};
  const domLabelEl = document.getElementById("insp-domain-label");
  const domPctEl = document.getElementById("insp-domain-pct");
  const domFillEl = document.getElementById("insp-domain-fill");
  const domNextEl = document.getElementById("insp-domain-next");
  const domListEl = document.getElementById("domain-topics-list");
  if (domLabelEl && domPctEl && domFillEl && domNextEl) {
    const learnedCount = dp.learned_count ?? 0;
    const totalTopics = dp.total_topics ?? 0;
    const masteryPct = dp.mastery_pct ?? 0;
    domLabelEl.textContent = dp.domain || citizen.occupation;
    domPctEl.textContent = `${learnedCount}/${totalTopics} (${Math.round(masteryPct)}%)`;
    domFillEl.style.width = `${Math.min(100, Math.max(0, masteryPct))}%`;
    domNextEl.textContent = dp.next_topic
      ? `Next topic: ${dp.next_topic}`
      : totalTopics > 0
      ? "All domain topics mastered!"
      : "Next topic: —";
  }
  if (domListEl) {
    domListEl.innerHTML = "";
    (dp.unlearned_topics || dp.all_topics || []).forEach((t) => {
      const opt = document.createElement("option");
      opt.value = t;
      domListEl.appendChild(opt);
    });
  }

  const knowEl = document.getElementById("insp-knowledge");
  if (knowEl) {
    knowEl.innerHTML = "";
    const insights = learning.insights || [];
    if (insights.length > 0 && ((ppo.updates || 0) > 0 || (learning.episodes || 0) > 0)) {
      const insCard = document.createElement("div");
      insCard.className = "memory-item";
      const vLoss = typeof ppo.value_loss === "number" ? ppo.value_loss.toFixed(3) : "0.000";
      const kl = typeof ppo.approx_kl === "number" ? ppo.approx_kl.toFixed(4) : "0.0000";
      insCard.innerHTML = `
        <div class="memory-meta"><span>Learned PPO Policy</span><span>V-Loss ${vLoss} • KL ${kl}</span></div>
        <div class="memory-desc">${insights.join(" • ")}</div>
      `;
      knowEl.appendChild(insCard);
    }
    const items = learning.knowledge || [];
    if (items.length === 0 && knowEl.children.length === 0) {
      knowEl.innerHTML = `<div class="muted">No web knowledge learned yet.</div>`;
    } else {
      items.forEach((k) => {
        const card = document.createElement("div");
        card.className = "memory-item";
        const badge = k.in_domain
          ? `<span class="domain-badge">[DOMAIN]</span> ${k.topic}`
          : k.topic;
        card.innerHTML = `
          <div class="memory-meta">
            <span>${badge}</span>
            <span>${k.source || "web"}</span>
          </div>
          <div class="memory-desc">${k.summary}</div>
        `;
        knowEl.appendChild(card);
      });
    }
  }

  const relEl = document.getElementById("insp-relationships");
  if (relEl) {
    relEl.innerHTML = "";
    const rels = citizen.relationships || [];
    if (rels.length === 0) {
      relEl.innerHTML = `<div class="muted">No social bonds formed yet.</div>`;
    } else {
      rels.forEach((r) => {
        const item = document.createElement("div");
        item.className = "memory-item";
        item.innerHTML = `
          <div class="memory-meta">
            <span>${r.name} • ${r.label}</span>
            <span>affinity ${r.affinity}</span>
          </div>
          <div class="memory-desc">${r.last_topic || `${r.interactions} conversations`}</div>
        `;
        relEl.appendChild(item);
      });
    }
  }

  const memEl = document.getElementById("insp-memories");
  if (memEl) {
    memEl.innerHTML = "";
    const memories = citizen.memories || [];
    if (memories.length === 0) {
      memEl.innerHTML = `<div class="muted">No memories recorded yet.</div>`;
    } else {
      memories.forEach((m) => {
        const item = document.createElement("div");
        item.className = "memory-item";
        item.innerHTML = `
          <div class="memory-meta">
            <span>${m.event_type.toUpperCase()} • imp ${m.importance}/10</span>
            <span>${m.location}</span>
          </div>
          <div class="memory-desc">${m.description}</div>
        `;
        memEl.appendChild(item);
      });
    }
  }
}

const speechBubbles = new Map();
let lastRenderedChatKey = "";

function formatRichText(raw) {
  const escaped = escapeHtml(raw);
  const inline = (s) =>
    s
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/\*([^*\n]+)\*/g, "<em>$1</em>");

  return escaped
    .split(/\n{2,}/)
    .map((block) => {
      const lines = block.split("\n").map((l) => l.trim()).filter(Boolean);
      if (lines.length === 0) return "";
      if (lines.every((l) => /^[-•]\s+/.test(l))) {
        return `<ul class="rich-list">${lines.map((l) => `<li>${inline(l.replace(/^[-•]\s+/, ""))}</li>`).join("")}</ul>`;
      }
      if (lines.length > 1 && lines.slice(1).every((l) => /^[-•]\s+/.test(l))) {
        return `<p class="rich-p">${inline(lines[0])}</p><ul class="rich-list">${lines.slice(1).map((l) => `<li>${inline(l.replace(/^[-•]\s+/, ""))}</li>`).join("")}</ul>`;
      }
      return `<p class="rich-p">${lines.map((l) => inline(l)).join("<br />")}</p>`;
    })
    .join("");
}

function escapeHtml(raw) {
  return String(raw ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function showSpeechBubble(citizenId, text, durationMs = 7000) {
  const short = String(text || "").replace(/\s+/g, " ").trim().slice(0, 42);
  const label = short.length === 42 ? `${short}...` : short;
  speechBubbles.set(citizenId, { text: label, expiresAt: performance.now() + durationMs });
  if (worldState) {
    syncCitizens3D(worldState.citizens);
  }
}

function renderChatLog(citizen) {
  const nameEl = document.getElementById("chat-citizen-name");
  const logEl = document.getElementById("insp-chat-log");
  const moodEl = document.getElementById("chat-mood-pill");
  if (!logEl) return;
  if (nameEl) nameEl.textContent = citizen.name;

  const history = citizen.chat_history || [];
  const last = history.length > 0 ? history[history.length - 1] : null;
  const sig = `${citizen.citizen_id}:${history.length}:${last ? last.timestamp + last.text : ""}`;
  if (sig === lastRenderedChatKey) return;
  lastRenderedChatKey = sig;

  if (moodEl) {
    const lastAi = [...history].reverse().find((m) => m.role === "assistant");
    moodEl.textContent = lastAi ? `${lastAi.mood || "ready"} • ${lastAi.source || "ai"}` : "ready";
  }

  logEl.innerHTML = "";
  if (history.length === 0) {
    logEl.innerHTML = `<div class="muted">Say hi to ${escapeHtml(citizen.name)}! Ask about their studies, PPO habits, friends, or suggest what to do next.</div>`;
    return;
  }

  history.forEach((msg) => {
    const row = document.createElement("div");
    row.className = `chat-msg ${msg.role === "user" ? "user" : "assistant"}`;
    const metaLabel = msg.role === "user" ? (msg.sender || "You") : `${msg.sender || citizen.name} (${msg.mood || "ai"})`;
    const actionHtml = msg.action_taken
      ? `<div class="chat-action-pill">→ ${escapeHtml(msg.action_taken.activity)} @ ${escapeHtml(msg.action_taken.location)}</div>`
      : "";
    const lw = msg.learned_web;
    let webHtml = "";
    if (lw) {
      const sources = Array.isArray(lw.sources) && lw.sources.length > 0
        ? lw.sources
        : lw.url
        ? [{ url: lw.url, domain: lw.source || lw.topic }]
        : [];
      webHtml = sources
        .slice(0, 3)
        .map((s) => `<a class="chat-web-pill" href="${escapeHtml(s.url)}" target="_blank" rel="noopener noreferrer">🌐 ${escapeHtml(s.domain || lw.topic)} ↗</a>`)
        .join("");
    }
    row.innerHTML = `
      <div class="chat-meta"><span>${escapeHtml(metaLabel)}</span><span>${escapeHtml((msg.timestamp || "").slice(11, 16))}</span></div>
      <div>${msg.role === "assistant" ? formatRichText(msg.text) : escapeHtml(msg.text)}</div>
      ${webHtml}
      ${actionHtml}
    `;
    logEl.appendChild(row);
  });
  logEl.scrollTop = logEl.scrollHeight;
}

async function sendChatMessage(message) {
  const clean = String(message || "").trim();
  if (!clean || !selectedCitizenId) return;
  const input = document.getElementById("chat-input");
  const sendBtn = document.getElementById("btn-chat-send");
  if (!isLiveConnected) {
    const localCitizen = worldState?.citizens?.find((c) => c.citizen_id === selectedCitizenId);
    if (localCitizen) {
      localCitizen.chat_history = localCitizen.chat_history || [];
      const ts = new Date().toISOString().slice(0, 19);
      const reply = `Hey! I'm ${localCitizen.name} (${localCitizen.occupation}). Start the observer server for live AI conversations and memory saving.`;
      localCitizen.chat_history.push(
        { role: "user", sender: "You", text: clean, timestamp: ts },
        { role: "assistant", sender: localCitizen.name, text: reply, mood: "preview", source: "offline", timestamp: ts }
      );
      lastRenderedChatKey = "";
      renderChatLog(localCitizen);
      showSpeechBubble(localCitizen.citizen_id, reply);
      if (input) input.value = "";
    }
    return;
  }

  if (sendBtn) {
    sendBtn.textContent = "...";
    sendBtn.disabled = true;
  }
  try {
    worldState = await apiFetch("/api/chat", {
      method: "POST",
      body: JSON.stringify({ citizen_id: selectedCitizenId, message: clean, sender: "You" }),
    });
    if (input) input.value = "";
    const resp = worldState.chat_response;
    if (resp) {
      showSpeechBubble(resp.citizen_id, resp.reply);
      const actionNote = resp.action_taken
        ? ` (started ${resp.action_taken.activity} at ${resp.action_taken.location})`
        : "";
      showToast(`${resp.citizen_name} [${resp.mood}]: "${resp.reply.slice(0, 80)}${resp.reply.length > 80 ? "..." : ""}"${actionNote}`);
    }
    lastRenderedChatKey = "";
    syncCitizens3D(worldState.citizens);
    renderHUD(worldState);
  } catch (err) {
    showToast(err.message);
  } finally {
    if (sendBtn) {
      sendBtn.textContent = "Send";
      sendBtn.disabled = false;
    }
  }
}

function selectCitizen(citizenId, focusCamera = false) {
  selectedCitizenId = citizenId;
  if (worldState) {
    renderHUD(worldState);
    syncCitizens3D(worldState.citizens);
  }
  if (focusCamera) {
    const entity = citizenEntities.get(citizenId);
    if (entity) {
      controls.target.copy(entity.group.position).setY(1.5);
    }
  }
}

function showToast(msg) {
  const toast = document.getElementById("toast");
  toast.textContent = msg;
  toast.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => toast.classList.add("hidden"), 2800);
}

// ---------------------------------------------------------------------------
// Backend API Sync
// ---------------------------------------------------------------------------
async function apiFetch(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: res.statusText }));
    throw new Error(err.error || "Request failed");
  }
  return res.json();
}

async function pollState() {
  const connBadge = document.getElementById("conn-status");
  try {
    const data = await apiFetch("/api/state");
    isLiveConnected = true;
    connBadge.textContent = "LIVE API";
    connBadge.className = "badge badge-live";
    worldState = data;
    syncCitizens3D(data.citizens);
    renderHUD(data);
  } catch {
    if (!worldState) {
      worldState = structuredClone(FALLBACK_STATE);
      syncCitizens3D(worldState.citizens);
      renderHUD(worldState);
    }
    isLiveConnected = false;
    connBadge.textContent = "PREVIEW";
    connBadge.className = "badge badge-offline";
  }
}

// ---------------------------------------------------------------------------
// Wire UI Events & 3D Raycasting
// ---------------------------------------------------------------------------
function initUI() {
  const districtBar = document.getElementById("district-bar");
  BUILDINGS.slice(0, 7).forEach((b) => {
    const btn = document.createElement("button");
    btn.className = "district-chip";
    btn.textContent = b.name;
    btn.addEventListener("click", () => {
      followSelected = false;
      document.getElementById("btn-follow").textContent = "Follow in 3D";
      controls.target.set(b.x, 1.5, b.z);
    });
    districtBar.appendChild(btn);
  });

  const tabRoster = document.getElementById("tab-roster");
  const tabMind = document.getElementById("tab-mind");
  const rosterList = document.getElementById("citizen-list");
  const mindFeed = document.getElementById("mind-feed");
  if (tabRoster && tabMind && rosterList && mindFeed) {
    tabRoster.addEventListener("click", () => {
      tabRoster.classList.add("active");
      tabMind.classList.remove("active");
      rosterList.classList.remove("hidden");
      mindFeed.classList.add("hidden");
    });
    tabMind.addEventListener("click", () => {
      tabMind.classList.add("active");
      tabRoster.classList.remove("active");
      mindFeed.classList.remove("hidden");
      rosterList.classList.add("hidden");
    });
  }

  const btnThinkAll = document.getElementById("btn-think-all");
  if (btnThinkAll) {
    btnThinkAll.addEventListener("click", async () => {
      if (!isLiveConnected) return showToast("Start observer server to trigger city-wide AI thinking.");
      btnThinkAll.textContent = "Thinking...";
      btnThinkAll.disabled = true;
      try {
        worldState = await apiFetch("/api/think_all", { method: "POST", body: "{}" });
        syncCitizens3D(worldState.citizens);
        renderHUD(worldState);
        showToast("All citizens re-evaluated their plans!");
      } catch (err) {
        showToast(err.message);
      } finally {
        btnThinkAll.textContent = "City Think";
        btnThinkAll.disabled = false;
      }
    });
  }

  document.getElementById("btn-toggle-pause").addEventListener("click", async () => {
    if (!isLiveConnected) return showToast("Start observer server (`python -m elysium.observer.server`) for live control.");
    const endpoint = worldState?.world?.paused ? "/api/resume" : "/api/pause";
    worldState = await apiFetch(endpoint, { method: "POST" });
    syncCitizens3D(worldState.citizens);
    renderHUD(worldState);
  });

  document.getElementById("speed-select").addEventListener("change", async (e) => {
    if (!isLiveConnected) return showToast("Preview mode: start observer server for live speed control.");
    worldState = await apiFetch("/api/speed", {
      method: "POST",
      body: JSON.stringify({ speed: Number(e.target.value) }),
    });
    renderHUD(worldState);
  });

  document.getElementById("btn-advance-1h").addEventListener("click", async () => {
    if (!isLiveConnected) return showToast("Preview mode: start observer server to advance time.");
    worldState = await apiFetch("/api/advance", { method: "POST", body: JSON.stringify({ hours: 1 }) });
    syncCitizens3D(worldState.citizens);
    renderHUD(worldState);
  });

  document.getElementById("btn-advance-4h").addEventListener("click", async () => {
    if (!isLiveConnected) return showToast("Preview mode: start observer server to advance time.");
    worldState = await apiFetch("/api/advance", { method: "POST", body: JSON.stringify({ hours: 4 }) });
    syncCitizens3D(worldState.citizens);
    renderHUD(worldState);
  });

  async function jumpToSolarHour(hour, label) {
    if (!isLiveConnected) {
      targetHourFloat = hour;
      if (worldState?.world?.calendar) {
        worldState.world.calendar.hour = Math.floor(hour);
        worldState.world.calendar.minute = Math.round((hour % 1) * 60);
      }
      showToast(`Previewed ${label}`);
      return;
    }
    worldState = await apiFetch("/api/advance_to", {
      method: "POST",
      body: JSON.stringify({ hour }),
    });
    syncCitizens3D(worldState.citizens);
    renderHUD(worldState);
    showToast(`World advanced to ${label}`);
  }

  document.getElementById("btn-sunrise").addEventListener("click", () => jumpToSolarHour(6.25, "Sunrise (06:15)"));
  document.getElementById("btn-sunset").addEventListener("click", () => jumpToSolarHour(18.25, "Sunset (18:15)"));

  const btnTrainAll = document.getElementById("btn-train-all");
  if (btnTrainAll) {
    btnTrainAll.addEventListener("click", async () => {
      if (!isLiveConnected) return showToast("Start observer server to train AI models.");
      btnTrainAll.textContent = "Training...";
      btnTrainAll.disabled = true;
      try {
        worldState = await apiFetch("/api/train", {
          method: "POST",
          body: JSON.stringify({ epochs: 40, ppo_epochs: 4 }),
        });
        syncCitizens3D(worldState.citizens);
        renderHUD(worldState);
        showToast("Trained all 10 citizen PPO actor-critic models (40 steps, 4 PPO epochs)!");
      } catch (err) {
        showToast(err.message);
      } finally {
        btnTrainAll.textContent = "Train AIs";
        btnTrainAll.disabled = false;
      }
    });
  }

  const learnForm = document.getElementById("learn-form");
  if (learnForm) {
    learnForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!selectedCitizenId) return;
      if (!isLiveConnected) return showToast("Start observer server to fetch live web knowledge.");
      const topicInput = document.getElementById("learn-topic");
      const btnLearn = document.getElementById("btn-learn-web");
      const topic = topicInput.value.trim();
      btnLearn.textContent = "...";
      btnLearn.disabled = true;
      try {
        worldState = await apiFetch("/api/learn", {
          method: "POST",
          body: JSON.stringify({ citizen_id: selectedCitizenId, topic: topic || null }),
        });
        topicInput.value = "";
        syncCitizens3D(worldState.citizens);
        renderHUD(worldState);
        const item = worldState.learned_items?.[0];
        showToast(item ? `${item.citizen} learned about ${item.topic}!` : "Learned from web!");
      } catch (err) {
        showToast(err.message);
      } finally {
        btnLearn.textContent = "Learn";
        btnLearn.disabled = false;
      }
    });
  }

  const btnLearnDomain = document.getElementById("btn-learn-domain");
  if (btnLearnDomain) {
    btnLearnDomain.addEventListener("click", async () => {
      if (!selectedCitizenId) return;
      if (!isLiveConnected) return showToast("Start observer server to teach full domain curriculum.");
      btnLearnDomain.textContent = "Learning Domain...";
      btnLearnDomain.disabled = true;
      try {
        worldState = await apiFetch("/api/learn_domain", {
          method: "POST",
          body: JSON.stringify({ citizen_id: selectedCitizenId }),
        });
        syncCitizens3D(worldState.citizens);
        renderHUD(worldState);
        const count = worldState.domain_report?.topics_learned ?? 0;
        showToast(`Learned ${count} domain topic(s) into long-term memory!`);
      } catch (err) {
        showToast(err.message);
      } finally {
        btnLearnDomain.textContent = "Learn Full Domain Curriculum";
        btnLearnDomain.disabled = false;
      }
    });
  }

  const btnLearnDomains = document.getElementById("btn-learn-domains");
  if (btnLearnDomains) {
    btnLearnDomains.addEventListener("click", async () => {
      if (!isLiveConnected) return showToast("Start observer server to teach all citizen domains.");
      btnLearnDomains.textContent = "Learning...";
      btnLearnDomains.disabled = true;
      try {
        worldState = await apiFetch("/api/learn_domain", {
          method: "POST",
          body: JSON.stringify({}),
        });
        syncCitizens3D(worldState.citizens);
        renderHUD(worldState);
        const count = worldState.domain_report?.topics_learned ?? 0;
        showToast(`All citizens mastered ${count} new domain topic(s)!`);
      } catch (err) {
        showToast(err.message);
      } finally {
        btnLearnDomains.textContent = "Learn Domains";
        btnLearnDomains.disabled = false;
      }
    });
  }

  document.getElementById("btn-reset-cam").addEventListener("click", () => {
    followSelected = false;
    document.getElementById("btn-follow").textContent = "Follow in 3D";
    camera.position.set(42, 36, 48);
    controls.target.set(0, 1, 0);
  });

  document.getElementById("btn-follow").addEventListener("click", () => {
    followSelected = !followSelected;
    document.getElementById("btn-follow").textContent = followSelected ? "Stop Following" : "Follow in 3D";
  });

  document.getElementById("btn-think").addEventListener("click", async () => {
    if (!selectedCitizenId) return;
    if (!isLiveConnected) return showToast("Start observer server (`python -m elysium.observer.server`) to trigger AI thinking.");
    const btn = document.getElementById("btn-think");
    btn.textContent = "Thinking...";
    btn.disabled = true;
    try {
      worldState = await apiFetch("/api/think", {
        method: "POST",
        body: JSON.stringify({ citizen_id: selectedCitizenId }),
      });
      syncCitizens3D(worldState.citizens);
      renderHUD(worldState);
      const updated = worldState.citizens.find((c) => c.citizen_id === selectedCitizenId);
      if (updated) {
        showToast(`${updated.name} (${updated.decision_source}): "${updated.current_thought}"`);
      }
    } catch (err) {
      showToast(err.message);
    } finally {
      btn.textContent = "Think Now";
      btn.disabled = false;
    }
  });

  function openChatWindow() {
    const query = selectedCitizenId ? `?citizen=${encodeURIComponent(selectedCitizenId)}` : "";
    const url = `chat.html${query}`;
    const win = window.open(url, "elysium_chat", "width=1180,height=760,resizable=yes,scrollbars=yes");
    if (!win) {
      window.open(url, "_blank");
    } else {
      win.focus();
    }
  }

  document.getElementById("btn-open-chat")?.addEventListener("click", openChatWindow);
  document.getElementById("btn-popout-chat")?.addEventListener("click", openChatWindow);

  const chatForm = document.getElementById("chat-form");
  if (chatForm) {
    chatForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const input = document.getElementById("chat-input");
      if (!input) return;
      await sendChatMessage(input.value);
    });
  }

  document.querySelectorAll(".chat-chip").forEach((chip) => {
    chip.addEventListener("click", async () => {
      const msg = chip.getAttribute("data-msg") || chip.textContent;
      await sendChatMessage(msg);
    });
  });

  document.getElementById("assign-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!selectedCitizenId) return;
    if (!isLiveConnected) return showToast("Preview mode: start observer server to assign activities.");
    const activity = document.getElementById("assign-activity").value;
    const hours = Number(document.getElementById("assign-hours").value || 1);
    try {
      worldState = await apiFetch("/api/activity", {
        method: "POST",
        body: JSON.stringify({ citizen_id: selectedCitizenId, activity, hours }),
      });
      syncCitizens3D(worldState.citizens);
      renderHUD(worldState);
      showToast(`Assigned ${activity} (${hours}h) to ${selectedCitizenId}`);
    } catch (err) {
      showToast(err.message);
    }
  });

  // 3D Click picking
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  let downPos = { x: 0, y: 0 };

  renderer.domElement.addEventListener("pointerdown", (e) => {
    downPos = { x: e.clientX, y: e.clientY };
  });

  renderer.domElement.addEventListener("pointerup", (e) => {
    const dist = Math.hypot(e.clientX - downPos.x, e.clientY - downPos.y);
    if (dist > 5) return; // ignore orbit drags

    pointer.x = (e.clientX / window.innerWidth) * 2 - 1;
    pointer.y = -(e.clientY / window.innerHeight) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);

    const hits = raycaster.intersectObjects(clickableMeshes, false);
    if (hits.length === 0) return;

    const { citizenId, buildingId } = hits[0].object.userData;
    if (citizenId) {
      selectCitizen(citizenId, true);
    } else if (buildingId && BUILDING_MAP[buildingId]) {
      const b = BUILDING_MAP[buildingId];
      followSelected = false;
      controls.target.set(b.x, 1.5, b.z);
      showToast(`Focused on ${b.name}`);
    }
  });
}

// ---------------------------------------------------------------------------
// Animation Loop
// ---------------------------------------------------------------------------
const clock3D = new THREE.Clock();

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock3D.getDelta(), 0.1);
  const elapsed = clock3D.elapsedTime;

  // Smoothly sweep sun/moon across sky toward current world clock hour
  let hourDiff = targetHourFloat - displayHourFloat;
  if (hourDiff < -12) hourDiff += 24;
  if (hourDiff > 12) hourDiff -= 24;
  if (Math.abs(hourDiff) > 0.001) {
    const step = Math.sign(hourDiff) * Math.min(Math.abs(hourDiff), dt * 4.5);
    displayHourFloat = (displayHourFloat + step + 24) % 24;
  } else {
    displayHourFloat = targetHourFloat;
  }
  applySolarAtmosphere(displayHourFloat);

  if (plazaCrystal) {
    plazaCrystal.rotation.y += dt * 0.9;
    plazaCrystal.position.y = 2.6 + Math.sin(elapsed * 2) * 0.25;
  }

  citizenEntities.forEach((entity) => {
    const pos = entity.group.position;
    const activeWaypoint = entity.waypoints.length > 0 ? entity.waypoints[0] : entity.targetPos;
    const dist = pos.distanceTo(activeWaypoint);

    // Reset posture transforms before applying state animation
    entity.bodyPivot.rotation.x = 0;
    entity.bodyPivot.position.y = 0;
    entity.leftArm.rotation.x = 0;
    entity.rightArm.rotation.x = 0;

    if (dist > 0.25) {
      const step = Math.min(dist, dt * 10.5);
      const dir = activeWaypoint.clone().sub(pos).normalize();
      pos.addScaledVector(dir, step);
      entity.group.rotation.y = Math.atan2(dir.x, dir.z);

      // Full street-walking stride (legs + opposite arms)
      const swing = Math.sin(elapsed * 11 + entity.index) * 0.55;
      entity.leftLeg.rotation.x = swing;
      entity.rightLeg.rotation.x = -swing;
      entity.leftArm.rotation.x = -swing * 0.85;
      entity.rightArm.rotation.x = swing * 0.85;
      entity.bodyPivot.position.y = Math.abs(Math.sin(elapsed * 11 + entity.index)) * 0.08;
    } else if (entity.waypoints.length > 0) {
      entity.waypoints.shift();
    } else {
      entity.leftLeg.rotation.x = 0;
      entity.rightLeg.rotation.x = 0;
      const act = entity.citizen.current_activity;

      if (entity.citizen.status !== "alive") {
        entity.bodyPivot.rotation.x = -Math.PI / 2;
        entity.bodyPivot.position.y = 0.35;
      } else if (act === "sleep") {
        entity.bodyPivot.rotation.x = -Math.PI / 2;
        entity.bodyPivot.position.y = 0.42 + Math.sin(elapsed * 1.5 + entity.index) * 0.03;
      } else if (act === "work") {
        entity.bodyPivot.rotation.x = 0.12;
        entity.leftArm.rotation.x = -0.6 + Math.sin(elapsed * 7 + entity.index) * 0.35;
        entity.rightArm.rotation.x = -0.6 - Math.sin(elapsed * 7 + entity.index) * 0.35;
      } else if (act === "eat") {
        entity.rightArm.rotation.x = -0.9 + Math.sin(elapsed * 5 + entity.index) * 0.35;
        entity.leftArm.rotation.x = -0.3;
      } else if (act === "socialize") {
        entity.leftArm.rotation.x = -0.4 + Math.sin(elapsed * 4.5 + entity.index) * 0.3;
        entity.rightArm.rotation.x = -0.4 + Math.cos(elapsed * 4.5 + entity.index) * 0.3;
        entity.group.rotation.y += dt * 0.6;
      } else if (act === "walk") {
        // Patrol stroll around current destination
        const b = BUILDING_MAP[entity.citizen.location] || BUILDING_MAP["plaza"];
        const patrolAngle = elapsed * 0.65 + entity.index;
        const r = b.type === "plaza" ? 4.2 : Math.max(b.w, b.d) * 0.5 + 2.6;
        const patrolTarget = new THREE.Vector3(
          b.x + Math.cos(patrolAngle) * r,
          0,
          b.z + Math.sin(patrolAngle) * r
        );
        const pDir = patrolTarget.clone().sub(pos);
        if (pDir.length() > 0.1) {
          pDir.normalize();
          pos.addScaledVector(pDir, dt * 3.5);
          entity.group.rotation.y = Math.atan2(pDir.x, pDir.z);
          const swing = Math.sin(elapsed * 8 + entity.index) * 0.45;
          entity.leftLeg.rotation.x = swing;
          entity.rightLeg.rotation.x = -swing;
          entity.leftArm.rotation.x = -swing * 0.7;
          entity.rightArm.rotation.x = swing * 0.7;
        }
      } else {
        entity.bodyPivot.position.y = Math.abs(Math.sin(elapsed * 2.2 + entity.index)) * 0.06;
      }
    }
  });

  if (followSelected && selectedCitizenId && citizenEntities.has(selectedCitizenId)) {
    const target = citizenEntities.get(selectedCitizenId).group.position;
    controls.target.lerp(new THREE.Vector3(target.x, 1.5, target.z), 0.08);
  }

  controls.update();
  renderer.render(scene, camera);
}

window.addEventListener("resize", () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// Boot
buildCelestialSystem();
buildCityEnvironment();
buildBuildings();
initUI();
pollState();
setInterval(pollState, 1000);
animate();
