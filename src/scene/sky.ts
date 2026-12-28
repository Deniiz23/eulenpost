import {
  AdditiveBlending,
  BackSide,
  BufferGeometry,
  CanvasTexture,
  Color,
  Float32BufferAttribute,
  Group,
  Mesh,
  Points,
  ShaderMaterial,
  SphereGeometry,
  Sprite,
  SpriteMaterial,
  SRGBColorSpace,
  type Texture,
} from 'three';
import { MOON_DIRECTION } from './flight';
import { NOISE } from './noise';

const STAR_COUNT = 1100;
const SNOW_COUNT = 140;

/** In scene units. */
const MOON = { distance: 130, radius: 5.2 };

const PASS_DIRECTION = /* glsl */ `
  varying vec3 vDirection;
  void main() {
    vDirection = normalize(position);
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }`;

const CLOUD_NOISE = /* glsl */ `
  ${NOISE}
  float fbm(vec2 p) {
    float sum = 0.0, weight = 0.5;
    for (int i = 0; i < 5; i++) {
      sum += weight * noise(p);
      p = mat2(1.6, 1.2, -1.2, 1.6) * p;
      weight *= 0.5;
    }
    return sum;
  }`;

/** From the shore the night is green, as in the picture of the valley. On the flight to the hall it gets as blue as the light on the castle. */
const NIGHTS = {
  zenith: [new Color('#010a14'), new Color('#020918')],
  middle: [new Color('#04243a'), new Color('#071f42')],
  horizon: [new Color('#0d4a68'), new Color('#15396b')],
} as const;

const createDome = () =>
  new Mesh(
    new SphereGeometry(180, 32, 24),
    new ShaderMaterial({
      side: BackSide,
      depthWrite: false,
      uniforms: {
        time: { value: 0 },
        zenith: { value: NIGHTS.zenith[0].clone() },
        middle: { value: NIGHTS.middle[0].clone() },
        horizon: { value: NIGHTS.horizon[0].clone() },
        moonDirection: { value: MOON_DIRECTION },
      },
      vertexShader: PASS_DIRECTION,
      fragmentShader: /* glsl */ `
        uniform float time;
        uniform vec3 zenith, middle, horizon, moonDirection;
        varying vec3 vDirection;

        ${CLOUD_NOISE}

        void main() {
          vec3 direction = normalize(vDirection);
          float height = direction.y;
          vec3 color = mix(horizon, middle, smoothstep(0.0, 0.3, height));
          color = mix(color, zenith, smoothstep(0.25, 0.7, height));
          float halo = max(dot(direction, moonDirection), 0.0);
          // Moonlight scattered by the air, close and wide.
          color += vec3(0.05, 0.12, 0.18) * pow(halo, 26.0) * 0.45 + vec3(0.16, 0.2, 0.23) * pow(halo, 320.0) * 0.5;

          // Below the horizon the landscape covers everything.
          if (height > 0.03) {
            vec2 view = direction.xy / max(-direction.z, 0.2);

            // Dark banks of cloud. Only near the moon their edges catch some light.
            float mass = fbm(vec2(view.x * 1.9 + time * 0.006, view.y * 5.2 - time * 0.0015) + 20.0);
            float cloud = smoothstep(0.44, 0.7, mass) * smoothstep(0.03, 0.18, height) * smoothstep(0.95, 0.4, height);
            float rim = smoothstep(0.42, 0.5, mass) * smoothstep(0.64, 0.5, mass);
            vec3 lit = vec3(0.0025, 0.008, 0.014) + vec3(0.34, 0.37, 0.4) * pow(halo, 150.0) * (0.35 + rim) + vec3(0.02, 0.045, 0.07) * pow(halo, 14.0) * rim;
            color = mix(color, lit, cloud * 0.88);
          }
          // Dithering against banding in the dark gradient.
          color += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) / 255.0;
          gl_FragColor = vec4(color, 1.0);
          #include <colorspace_fragment>
        }`,
    }),
  );

const createStars = (pixelRatio: number) => {
  const positions: number[] = [];
  const seeds: number[] = [];
  while (seeds.length < STAR_COUNT) {
    // Only the part of the sky in front of the camera.
    const azimuth = (Math.random() - 0.5) * Math.PI * 0.9;
    const height = 0.04 + Math.random() * 0.9;
    const flat = Math.sqrt(1 - height * height);
    positions.push(Math.sin(azimuth) * flat * 170, height * 170, -Math.cos(azimuth) * flat * 170);
    seeds.push(Math.random());
  }
  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new Float32BufferAttribute(positions, 3));
  geometry.setAttribute('seed', new Float32BufferAttribute(seeds, 1));

  return new Points(
    geometry,
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
      uniforms: { time: { value: 0 }, pixelRatio: { value: pixelRatio } },
      vertexShader: /* glsl */ `
        uniform float time, pixelRatio;
        attribute float seed;
        varying float vLight;
        varying float vSeed;
        void main() {
          vSeed = seed;
          float magnitude = pow(seed, 9.0);
          float twinkle = 0.72 + 0.28 * sin(time * (0.6 + seed * 2.4) + seed * 90.0);
          vLight = (0.4 + 0.6 * magnitude) * twinkle;
          gl_PointSize = (1.7 + 4.2 * magnitude) * pixelRatio;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        varying float vLight;
        varying float vSeed;
        void main() {
          float falloff = smoothstep(0.5, 0.0, length(gl_PointCoord - 0.5));
          vec3 tint = mix(vec3(0.75, 0.84, 1.0), vec3(1.0, 0.88, 0.7), fract(vSeed * 17.0));
          gl_FragColor = vec4(tint, falloff * vLight);
        }`,
    }),
  );
};

const createGlowTexture = () => {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 256;
  const context = canvas.getContext('2d')!;
  const gradient = context.createRadialGradient(128, 128, 0, 128, 128, 128);
  gradient.addColorStop(0, 'rgb(222 226 255 / 70%)');
  gradient.addColorStop(0.3, 'rgb(150 172 240 / 20%)');
  gradient.addColorStop(1, 'rgb(120 140 210 / 0%)');
  context.fillStyle = gradient;
  context.fillRect(0, 0, 256, 256);
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  return texture;
};

const createMoon = (surface: Texture) => {
  const moon = new Group();
  surface.colorSpace = SRGBColorSpace;
  const disc = new Mesh(
    new SphereGeometry(MOON.radius, 64, 48),
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      uniforms: { surface: { value: surface } },
      vertexShader: /* glsl */ `
        varying vec2 vUv;
        varying float vFacing;
        void main() {
          vUv = uv;
          vec4 view = modelViewMatrix * vec4(position, 1.0);
          vFacing = dot(normalize(normalMatrix * normal), normalize(-view.xyz));
          gl_Position = projectionMatrix * view;
        }`,
      fragmentShader: /* glsl */ `
        uniform sampler2D surface;
        varying vec2 vUv;
        varying float vFacing;
        void main() {
          vec3 color = texture2D(surface, vUv).rgb * vec3(1.18, 1.08, 0.9);
          // Darker towards the limb, where the air of the night swallows the outline.
          float limb = sqrt(max(vFacing, 0.0));
          color = color * mix(0.5, 1.12, limb) + vec3(0.035, 0.055, 0.07) * (1.0 - limb);
          gl_FragColor = vec4(color, smoothstep(0.02, 0.5, vFacing));
          #include <colorspace_fragment>
        }`,
    }),
  );
  disc.rotation.y = -Math.PI / 2;
  const glow = new Sprite(
    new SpriteMaterial({ map: createGlowTexture(), blending: AdditiveBlending, depthWrite: false }),
  );
  glow.scale.setScalar(38);
  moon.add(glow, disc);
  moon.position.copy(MOON_DIRECTION).multiplyScalar(MOON.distance);
  return { object: moon, layers: [glow, disc] };
};

/** Clouds between us and the moon. Thin parts glow from behind, dense parts swallow its light. */
const createVeil = ({ radius, drift, stretch, density, seed }: { radius: number; drift: number; stretch: number; density: number; seed: number }) =>
  new Mesh(
    new SphereGeometry(radius, 32, 24),
    new ShaderMaterial({
      side: BackSide,
      transparent: true,
      depthWrite: false,
      uniforms: {
        time: { value: 0 },
        moonDirection: { value: MOON_DIRECTION },
        drift: { value: drift },
        stretch: { value: stretch },
        density: { value: density },
        seed: { value: seed },
      },
      vertexShader: PASS_DIRECTION,
      fragmentShader: /* glsl */ `
        uniform float time, drift, stretch, density, seed;
        uniform vec3 moonDirection;
        varying vec3 vDirection;
        ${CLOUD_NOISE}

        void main() {
          vec3 direction = normalize(vDirection);
          if (direction.z > -0.2 || direction.y < 0.05) discard;
          vec2 view = direction.xy / -direction.z;
          vec2 moon = moonDirection.xy / -moonDirection.z;
          vec2 p = vec2(view.x * stretch + time * drift, view.y * stretch * 3.4) + seed;
          // Curls, so the banks do not look like stripes.
          p += (vec2(noise(p * 1.7), noise(p * 1.7 + 9.0)) - 0.5) * 0.9;
          float mass = fbm(p);
          // There is always a wisp around the moon, mostly across its lower half.
          float beside = (view.y - moon.y + 0.022) / 0.03;
          mass += 0.2 * exp(-beside * beside) * smoothstep(0.75, 0.0, abs(view.x - moon.x));
          float cloud = smoothstep(0.45, 0.8, mass);
          cloud *= smoothstep(0.1, 0.3, direction.y) * smoothstep(0.92, 0.5, direction.y);

          float halo = max(dot(direction, moonDirection), 0.0);
          float through = pow(halo, 420.0) * 0.42 + pow(halo, 60.0) * 0.16;
          vec3 color = vec3(0.004, 0.014, 0.024) + vec3(0.62, 0.66, 0.66) * through * (1.0 - 0.72 * cloud);
          gl_FragColor = vec4(color, cloud * density);
          #include <colorspace_fragment>
        }`,
    }),
  );

const createSnow = (pixelRatio: number) => {
  const positions = Array.from({ length: SNOW_COUNT }, () => [
    (Math.random() - 0.5) * 9,
    Math.random() * 9,
    -1.4 - Math.random() * 13,
  ]).flat();
  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new Float32BufferAttribute(positions, 3));
  const snow = new Points(
    geometry,
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      uniforms: { time: { value: 0 }, pixelRatio: { value: pixelRatio } },
      vertexShader: /* glsl */ `
        uniform float time, pixelRatio;
        varying float vFade;
        void main() {
          vec3 flake = position;
          flake.y = mod(position.y - time * (0.22 + fract(position.x * 7.0) * 0.2), 9.0) - 3.5;
          flake.x += sin(time * 0.5 + position.y * 3.0) * 0.25;
          vec4 view = modelViewMatrix * vec4(flake, 1.0);
          vFade = smoothstep(15.0, 6.0, -view.z);
          gl_PointSize = clamp(16.0 / -view.z, 1.2, 6.0) * pixelRatio;
          gl_Position = projectionMatrix * view;
        }`,
      fragmentShader: /* glsl */ `
        varying float vFade;
        void main() {
          float falloff = smoothstep(0.5, 0.1, length(gl_PointCoord - 0.5));
          gl_FragColor = vec4(0.86, 0.9, 1.0, falloff * 0.5 * vFade);
        }`,
    }),
  );
  // The shader moves the flakes, so the original bounds do not apply.
  snow.frustumCulled = false;
  // In front of the landscape layers.
  snow.renderOrder = 10;
  return snow;
};

export function createSky(moonSurface: Texture, pixelRatio: number) {
  const dome = createDome();
  const stars = createStars(pixelRatio);
  const moon = createMoon(moonSurface);
  // Two layers at different speeds give the sky its depth.
  const veils = [
    createVeil({ radius: 124, drift: 0.011, stretch: 2.1, density: 0.86, seed: 31 }),
    createVeil({ radius: 118, drift: 0.024, stretch: 4.2, density: 0.55, seed: 57 }),
  ];
  const snow = createSnow(pixelRatio);
  const object = new Group();
  object.add(dome, stars, moon.object, ...veils, snow);
  // From back to front, and all of it behind the landscape.
  [stars, ...moon.layers, ...veils].forEach((layer, i) => {
    layer.renderOrder = i - 10;
  });

  return {
    object,
    setPixelRatio(ratio: number) {
      stars.material.uniforms.pixelRatio!.value = ratio;
      snow.material.uniforms.pixelRatio!.value = ratio;
    },
    /** @param blue how far the night has turned from green to blue */
    update(time: number, blue: number) {
      dome.material.uniforms.time!.value = time;
      for (const [name, [green, deep]] of Object.entries(NIGHTS)) dome.material.uniforms[name]!.value.lerpColors(green, deep, blue);
      stars.material.uniforms.time!.value = time;
      for (const veil of veils) veil.material.uniforms.time!.value = time;
      snow.material.uniforms.time!.value = time;
    },
  };
}
