// The 3D scene of "My code city". film.mjs opens it, then asks for its frames one by one.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const WIDTH = 1000;
const HEIGHT = 560;
const SCALE = 1.2;
const TILE = 2;
const FONT = "Inter, 'Segoe UI', 'Liberation Sans', Arial, sans-serif";
// From the lowest to the highest building
const BUILDINGS = ["A", "B", "E", "F", "D", "C", "G", "H"].map((letter) => `building_${letter}`);
const CARS = ["car_taxi", "car_hatchback", "car_sedan", "car_stationwagon"];
const OTHERS = ["base", "bush", "bench", "streetlight", "watertower", "road_straight", "road_straight_crossing", "road_junction", "road_tsplit", "road_corner_curved"];

/** Same "random" numbers at each run, so the city does not change without a reason. */
function randomizer(seed) {
  return () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };
}

/** Blend the colors of the models with the purple palette, and make a map of the lit windows. */
function nightTextures(image) {
  const make = () => Object.assign(document.createElement("canvas"), { width: 1024, height: 1024 });
  const day = make();
  const context = day.getContext("2d", { willReadFrequently: true });
  context.drawImage(image, 0, 0, 1024, 1024);
  const pixels = context.getImageData(0, 0, 1024, 1024);
  const [dark, light] = [[43, 18, 76], [251, 214, 226]];
  for (let i = 0; i < pixels.data.length; i += 4) {
    const [r, g, b] = pixels.data.slice(i, i + 3);
    const luminance = (0.3 * r + 0.59 * g + 0.11 * b) / 255;
    for (let c = 0; c < 3; c++) {
      const tint = dark[c] + (light[c] - dark[c]) * luminance;
      pixels.data[i + c] = pixels.data[i + c] * 0.5 + tint * 0.5;
    }
  }
  context.putImageData(pixels, 0, 0);
  const windows = make();
  const glow = windows.getContext("2d");
  glow.fillStyle = "#000";
  glow.fillRect(0, 0, 1024, 1024);
  glow.fillStyle = "#ffb347";
  glow.fillRect(0, 770, 254, 254); // the glass color of the models
  return [day, windows].map((canvas) => {
    const texture = new THREE.CanvasTexture(canvas);
    texture.flipY = false;
    texture.colorSpace = THREE.SRGBColorSpace;
    return texture;
  });
}

async function loadModels() {
  const loader = new GLTFLoader();
  const models = {};
  let material;
  for (const name of [...BUILDINGS, ...CARS, ...OTHERS]) {
    const { scene } = await loader.loadAsync(`/models/${name}.gltf`);
    scene.traverse((part) => {
      if (!part.isMesh) return;
      if (!material) {
        const [map, emissiveMap] = nightTextures(part.material.map.image);
        material = new THREE.MeshStandardMaterial({ map, emissiveMap, emissive: "#ffffff", emissiveIntensity: 3, roughness: 0.85 });
      }
      part.material = material;
      part.castShadow = part.receiveShadow = true;
    });
    models[name] = scene;
  }
  const plain = material.clone();
  plain.emissiveIntensity = 0;
  for (const name of CARS) models[name].traverse((part) => part.isMesh && (part.material = plain));
  return models;
}

/** Blocks of 2 x 2 lots with roads around them. One lot per active day, small parks on the free ones. */
function buildCity(models, days) {
  const [blocksX, blocksZ] = days.length <= 8 ? [2, 1] : days.length <= 16 ? [2, 2] : [3, 2];
  const [tilesX, tilesZ] = [blocksX * 3 + 1, blocksZ * 3 + 1];
  const city = new THREE.Group();
  const random = randomizer(27);
  const place = (name, x, z, turn = 0, height = 1) => {
    const model = models[name].clone();
    model.position.set((x - (tilesX - 1) / 2) * TILE, 0, (z - (tilesZ - 1) / 2) * TILE);
    model.rotation.y = (turn * Math.PI) / 2;
    model.scale.y = height;
    city.add(model);
    return model;
  };

  const lots = [];
  for (let z = 0; z < tilesZ; z++) {
    for (let x = 0; x < tilesX; x++) {
      const [roadX, roadZ] = [x % 3 === 0, z % 3 === 0];
      if (!roadX && !roadZ) {
        lots.push({ x, z, turn: z % 3 === 1 ? 2 : 0 });
      } else if (roadX && roadZ) {
        const [left, right, top, bottom] = [x === 0, x === tilesX - 1, z === 0, z === tilesZ - 1];
        if ((left || right) && (top || bottom)) place("road_corner_curved", x, z, window.TURNS.corner[(bottom ? 2 : 0) + (right ? 1 : 0)]);
        else if (left || right || top || bottom) place("road_tsplit", x, z, window.TURNS.split[top ? 0 : bottom ? 1 : left ? 2 : 3]);
        else place("road_junction", x, z);
      } else {
        place((x + z) % 5 === 0 ? "road_straight_crossing" : "road_straight", x, z, roadX ? window.TURNS.straight : window.TURNS.straight + 1);
      }
    }
  }

  // Spread the active days between the blocks, the free lots become parks
  const order = lots.map((lot, i) => ({ lot, key: (i * 7) % lots.length })).sort((a, b) => a.key - b.key);
  const peak = Math.max(...days.map((day) => day.count), 1);
  order.forEach(({ lot, key }, i) => {
    if (i < days.length) {
      const share = Math.sqrt(days[i].count / peak);
      const model = BUILDINGS[Math.min(BUILDINGS.length - 1, Math.floor(share * BUILDINGS.length))];
      place(model, lot.x, lot.z, lot.turn, 0.85 + share * 0.55);
      return;
    }
    place("base", lot.x, lot.z);
    for (let n = 0; n < 9; n++) {
      const bush = place("bush", lot.x + (random() - 0.5) * 0.75, lot.z + (random() - 0.5) * 0.75, random() * 4);
      bush.position.y = 0.1;
      bush.scale.setScalar(1.6 + random() * 1.5);
    }
    place("bench", lot.x, lot.z + (key % 2 ? 0.38 : -0.38), key % 2 ? 0 : 2).position.y = 0.1;
  });

  for (let x = 0; x < tilesX; x += 3) {
    for (let z = 0; z < tilesZ; z += 3) {
      if (x < tilesX - 1 && z < tilesZ - 1) {
        const light = place("streetlight", x + 0.58, z + 0.58, 1);
        light.position.y = 0.1;
        const lamp = new THREE.PointLight("#ffb45e", 9, 7, 1.7);
        lamp.position.copy(light.position).add(new THREE.Vector3(-0.2, 1.1, -0.2));
        city.add(lamp);
      }
    }
  }
  return { city, sizeX: tilesX * TILE, sizeZ: tilesZ * TILE };
}

/** Position on a rectangle with round corners, at a distance from its start. */
function lane(halfX, halfZ, radius) {
  const path = new THREE.CurvePath();
  const [x, z] = [halfX, halfZ];
  const v = (a, b) => new THREE.Vector3(a, 0.1, b);
  const r = radius;
  path.add(new THREE.LineCurve3(v(-x + r, z), v(x - r, z)));
  path.add(new THREE.QuadraticBezierCurve3(v(x - r, z), v(x, z), v(x, z - r)));
  path.add(new THREE.LineCurve3(v(x, z - r), v(x, -z + r)));
  path.add(new THREE.QuadraticBezierCurve3(v(x, -z + r), v(x, -z), v(x - r, -z)));
  path.add(new THREE.LineCurve3(v(x - r, -z), v(-x + r, -z)));
  path.add(new THREE.QuadraticBezierCurve3(v(-x + r, -z), v(-x, -z), v(-x, -z + r)));
  path.add(new THREE.LineCurve3(v(-x, -z + r), v(-x, z - r)));
  path.add(new THREE.QuadraticBezierCurve3(v(-x, z - r), v(-x, z), v(-x + r, z)));
  return path;
}

function drawCard(context, data) {
  const write = (value, x, y, size, color = "#FBE4D8", weight = 400, align = "left") => {
    context.font = `${weight} ${size}px ${FONT}`;
    context.fillStyle = color;
    context.textAlign = align;
    context.fillText(value, x, y);
  };
  context.beginPath();
  context.arc(42, 44, 6, 0, 7);
  context.fillStyle = "#34d399";
  context.fill();
  write("My code city", 58, 52, 25, undefined, 700);
  write(`Updated ${data.updated}`, 964, 51, 16, "#DFB6B2", 400, "right");
  [
    [data.contributions, "contributions in a year"],
    [data.projects, "public projects"],
    [data.languages, "languages in my code"],
  ].forEach(([value, label], i) => {
    write(value.toLocaleString("en-US"), 36, 136 + i * 92, 46, undefined, 700);
    write(label, 36, 163 + i * 92, 18, "#DFB6B2");
  });
  write("One building = one active day", 36, 500, 16, "#DFB6B2");
  write("Taller = more contributions", 36, 524, 16, "#DFB6B2");
}

window.prepare = async (data) => {
  const models = await loadModels();
  const scene = new THREE.Scene();
  const { city, sizeX, sizeZ } = buildCity(models, data.days);
  scene.add(city);

  scene.add(new THREE.HemisphereLight("#c9a2ff", "#5a2a6e", 1.15));
  const moon = new THREE.DirectionalLight("#f3d3ff", 1.7);
  moon.position.set(-9, 15, 6);
  moon.castShadow = true;
  moon.shadow.mapSize.set(2048, 2048);
  Object.assign(moon.shadow.camera, { left: -14, right: 14, top: 14, bottom: -14, near: 1, far: 45 });
  moon.shadow.bias = -0.0006;
  moon.shadow.normalBias = 0.03;
  scene.add(moon);

  const outer = lane(sizeX / 2 - 0.62, sizeZ / 2 - 0.62, 0.75);
  const inner = lane(sizeX / 2 - 1.38, sizeZ / 2 - 1.38, 0.3);
  const traffic = [];
  for (const [path, direction] of [[outer, 1], [inner, -1]]) {
    for (let i = 0; i < 6; i++) {
      // Two models in turn: after two places the same car is back, so the loop has no jump
      const car = models[CARS[(i % 2) + (direction < 0 ? 2 : 0)]].clone();
      scene.add(car);
      traffic.push({ car, path, direction, start: i / 6 });
    }
  }

  const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, preserveDrawingBuffer: true });
  renderer.setSize(WIDTH * SCALE, HEIGHT * SCALE);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  const camera = new THREE.PerspectiveCamera(24, WIDTH / HEIGHT, 1, 100);
  camera.setViewOffset(WIDTH, HEIGHT, -135, 6, WIDTH, HEIGHT);

  const card = Object.assign(document.createElement("canvas"), { width: WIDTH * SCALE, height: HEIGHT * SCALE });
  const context = card.getContext("2d");
  context.scale(SCALE, SCALE);
  const random = randomizer(9);
  const stars = Array.from({ length: 70 }, () => [random() * WIDTH, random() * HEIGHT * 0.6, 0.5 + random(), random()]);
  const distance = Math.max(sizeX, sizeZ) * 2.32;

  window.frame = (progress) => {
    const angle = 0.72 + Math.sin(progress * 2 * Math.PI) * 0.3;
    camera.position.set(Math.sin(angle) * distance, distance * 0.66, Math.cos(angle) * distance);
    camera.lookAt(0, 0.4, 0);
    for (const { car, path, direction, start } of traffic) {
      const at = (((start + (direction * progress) / 3) % 1) + 1) % 1;
      car.position.copy(path.getPointAt(at)).setY(0.17);
      const tangent = path.getTangentAt(at).multiplyScalar(direction);
      car.rotation.y = Math.atan2(tangent.x, tangent.z);
    }
    renderer.render(scene, camera);

    context.clearRect(0, 0, WIDTH, HEIGHT);
    context.save();
    context.beginPath();
    context.roundRect(1, 1, WIDTH - 2, HEIGHT - 2, 18);
    context.clip();
    const sky = context.createLinearGradient(0, 0, WIDTH, HEIGHT);
    sky.addColorStop(0, "#190019");
    sky.addColorStop(0.55, "#2B124C");
    sky.addColorStop(1, "#522B5B");
    context.fillStyle = sky;
    context.fillRect(0, 0, WIDTH, HEIGHT);
    for (const [x, y, size, phase] of stars) {
      context.globalAlpha = 0.25 + 0.6 * Math.abs(Math.sin(Math.PI * (progress + phase)));
      context.fillStyle = "#FBE4D8";
      context.beginPath();
      context.arc(x, y, size, 0, 7);
      context.fill();
    }
    context.globalAlpha = 1;
    context.drawImage(renderer.domElement, 0, 0, WIDTH, HEIGHT);
    drawCard(context, data);
    context.restore();
    context.beginPath();
    context.roundRect(1, 1, WIDTH - 2, HEIGHT - 2, 18);
    context.strokeStyle = "#854F6C";
    context.lineWidth = 1.5;
    context.stroke();
    return card.toDataURL("image/png");
  };
};

// Quarter turns that line up the road models
window.TURNS = { straight: 0, corner: [0, 3, 1, 2], split: [0, 2, 1, 3] };
window.ready = true;
