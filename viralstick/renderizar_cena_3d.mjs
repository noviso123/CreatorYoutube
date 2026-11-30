import { chromium } from 'playwright';
import path from 'path';
import { fileURLToPath } from 'url';
import fs from 'fs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

/**
 * renderizar_cena_3d.mjs
 * Script CLI em Node.js que utiliza Playwright (Chromium Headless) e Three.js
 * para gerar imagens 3D estáticas e renders fotorealistas (PNG/JPEG)
 * sem necessidade de Blender, 100% acelerado no hardware local.
 * 
 * Uso:
 *   node renderizar_cena_3d.mjs --tipo [predio|quarto|sala|hospital|galpao] --out saida_3d.png --largura 1080 --altura 1920
 */

async function main() {
  const args = process.argv.slice(2);
  let tipo = 'sala';
  let outPath = path.join(__dirname, '..', 'saida', 'render_3d.png');
  let width = 1080;
  let height = 1920;
  let mood = 'dusk';

  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--tipo' && args[i+1]) tipo = args[++i];
    if (args[i] === '--out' && args[i+1]) outPath = path.resolve(args[++i]);
    if (args[i] === '--largura' && args[i+1]) width = parseInt(args[++i], 10);
    if (args[i] === '--altura' && args[i+1]) height = parseInt(args[++i], 10);
    if (args[i] === '--mood' && args[i+1]) mood = args[++i];
  }

  const outDir = path.dirname(outPath);
  if (!fs.existsSync(outDir)) {
    fs.mkdirSync(outDir, { recursive: true });
  }

  const browser = await chromium.launch({
    headless: true,
    args: ['--use-gl=angle', '--enable-webgl', '--no-sandbox']
  });

  const page = await browser.newPage({
    viewport: { width, height },
    deviceScaleFactor: 1
  });

  // Template HTML que injeta Three.js do node_modules local via CDN/Data URI ou ESM
  const threeJsPath = path.join(__dirname, 'node_modules', 'three', 'build', 'three.module.js');
  const threeCode = fs.readFileSync(threeJsPath, 'utf-8');

  const htmlContent = `
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    body, html { margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden; background: #000; }
    canvas { width: 100%; height: 100%; display: block; }
  </style>
</head>
<body>
  <canvas id="c"></canvas>
  <script type="module">
    ${threeCode.replace(/export\s*\{[^}]*\};?/g, '')}
    window.THREE = {
      Scene, PerspectiveCamera, WebGLRenderer, Color, DirectionalLight, HemisphereLight,
      AmbientLight, Mesh, MeshStandardMaterial, MeshBasicMaterial, BoxGeometry,
      CylinderGeometry, SphereGeometry, PlaneGeometry, PCFSoftShadowMap,
      ACESFilmicToneMapping, SRGBColorSpace, Vector3, Group, Fog
    };

    const canvas = document.getElementById('c');
    const W = ${width}, H = ${height};
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
    renderer.setSize(W, H);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.1;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(${mood === 'dusk' ? '0x1c1626' : '0x0d1117'});
    scene.fog = new THREE.Fog(scene.background, 15, 60);

    const camera = new THREE.PerspectiveCamera(38, W / H, 0.1, 100);
    camera.position.set(0, 3.2, 9.5);
    camera.lookAt(0, 1.6, 0);

    // Iluminação Cinematográfica de 3 Pontos (Key + Fill + Rim)
    const keyLight = new THREE.DirectionalLight(0xffdfa8, 2.8);
    keyLight.position.set(-4, 8, 3);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.width = 2048;
    keyLight.shadow.mapSize.height = 2048;
    scene.add(keyLight);

    const fillLight = new THREE.DirectionalLight(0x406085, 1.2);
    fillLight.position.set(4, 5, 4);
    scene.add(fillLight);

    const rimLight = new THREE.DirectionalLight(0xffb852, 2.0);
    rimLight.position.set(0, 5, -6);
    scene.add(rimLight);

    const hemiLight = new THREE.HemisphereLight(0x2d3748, 0x1a202c, 0.8);
    scene.add(hemiLight);

    // Piso com reflexo suave
    const floorGeo = new THREE.PlaneGeometry(30, 30);
    const floorMat = new THREE.MeshStandardMaterial({ color: 0x24202e, roughness: 0.6, metalness: 0.1 });
    const floor = new THREE.Mesh(floorGeo, floorMat);
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    scene.add(floor);

    // Construção dos elementos por maquete
    const cenarioTipo = '${tipo}';

    if (cenarioTipo === 'sala' || cenarioTipo === 'escritorio') {
      // Parede de Fundo Nobre
      const wallGeo = new THREE.BoxGeometry(16, 8, 0.4);
      const wallMat = new THREE.MeshStandardMaterial({ color: 0x1b1824, roughness: 0.8 });
      const wall = new THREE.Mesh(wallGeo, wallMat);
      wall.position.set(0, 4, -4);
      wall.receiveShadow = true;
      scene.add(wall);

      // Mesa executiva de mogno / vidro
      const tableTopGeo = new THREE.BoxGeometry(4.2, 0.15, 2.0);
      const tableMat = new THREE.MeshStandardMaterial({ color: 0x4a2511, roughness: 0.3, metalness: 0.2 });
      const table = new THREE.Mesh(tableTopGeo, tableMat);
      table.position.set(0, 1.4, 0);
      table.castShadow = true;
      table.receiveShadow = true;
      scene.add(table);

      // Pés da mesa
      const legMat = new THREE.MeshStandardMaterial({ color: 0x111115, metalness: 0.8, roughness: 0.2 });
      [-1.8, 1.8].forEach(lx => {
        const leg = new THREE.Mesh(new THREE.BoxGeometry(0.12, 1.4, 1.6), legMat);
        leg.position.set(lx, 0.7, 0);
        leg.castShadow = true;
        scene.add(leg);
      });

      // Pasta de documentos confidencial / testamento sobre a mesa
      const docGeo = new THREE.BoxGeometry(0.6, 0.04, 0.8);
      const docMat = new THREE.MeshStandardMaterial({ color: 0xa82424, roughness: 0.4 });
      const doc = new THREE.Mesh(docGeo, docMat);
      doc.position.set(-0.6, 1.5, 0.2);
      doc.rotation.y = 0.25;
      doc.castShadow = true;
      scene.add(doc);

      // Cadeira de couro imponente ao fundo
      const chairGeo = new THREE.BoxGeometry(1.2, 2.2, 0.2);
      const chairMat = new THREE.MeshStandardMaterial({ color: 0x18181f, roughness: 0.5 });
      const chair = new THREE.Mesh(chairGeo, chairMat);
      chair.position.set(0, 2.1, -1.2);
      chair.castShadow = true;
      scene.add(chair);
    } else {
      // Maquete Urbana / Prédios
      [-3.5, 0, 3.5].forEach((bx, idx) => {
        const bh = 5.0 + (idx * 2.2);
        const bGeo = new THREE.BoxGeometry(2.4, bh, 2.4);
        const bMat = new THREE.MeshStandardMaterial({ color: 0x2a2238, roughness: 0.7 });
        const bMesh = new THREE.Mesh(bGeo, bMat);
        bMesh.position.set(bx, bh / 2, -1.5);
        bMesh.castShadow = true;
        bMesh.receiveShadow = true;
        scene.add(bMesh);
      });
    }

    // Personagem 3D Estilizado Low-Poly (Corpo + Cabeça + Rim Light)
    const charGroup = new THREE.Group();
    charGroup.position.set(0, 0, 0.5);

    // Corpo / Tronco
    const torsoGeo = new THREE.CylinderGeometry(0.24, 0.18, 0.9, 16);
    const torsoMat = new THREE.MeshStandardMaterial({ color: 0x121216, roughness: 0.7 });
    const torso = new THREE.Mesh(torsoGeo, torsoMat);
    torso.position.y = 1.95;
    torso.castShadow = true;
    charGroup.add(torso);

    // Cabeça Expressiva Arredondada
    const headGeo = new THREE.SphereGeometry(0.32, 24, 24);
    const headMat = new THREE.MeshStandardMaterial({ color: 0x15151c, roughness: 0.6 });
    const head = new THREE.Mesh(headGeo, headMat);
    head.position.y = 2.65;
    head.castShadow = true;
    charGroup.add(head);

    scene.add(charGroup);

    // Renderiza o frame
    renderer.render(scene, camera);
    window.__RENDER_DONE__ = true;
  </script>
</body>
</html>
  `;

  await page.setContent(htmlContent);
  await page.waitForFunction(() => window.__RENDER_DONE__ === true, { timeout: 15000 });

  await page.screenshot({ path: outPath, type: 'png' });
  await browser.close();

  console.log(`[Three.js Headless] Render 3D concluído: ${outPath} (${width}x${height})`);
}

main().catch(err => {
  console.error('[ERRO 3D]', err);
  process.exit(1);
});
