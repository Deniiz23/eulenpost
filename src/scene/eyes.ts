import { Euler, Group, MathUtils, Matrix3, Matrix4, Mesh, MeshStandardMaterial, type Object3D, type SkinnedMesh, SphereGeometry } from 'three';

/* Bind pose of the model: the face looks along -y, +z is up. */
const EYE = { x: 0.67, y: -4.32, z: 4.02 };
const DEGREE = Math.PI / 180;

/** Part of a sphere around the eye, between two heights as seen from its centre. */
const createLid = (radius: number, from: number, to: number) => {
  const lid = new Group();
  const shell = (low: number, high: number, size: number, color: string) => {
    const geometry = new SphereGeometry(size, 14, 20, low * DEGREE, (high - low) * DEGREE);
    geometry.rotateZ(Math.PI / 2);
    lid.add(new Mesh(geometry, new MeshStandardMaterial({ color, roughness: 0.8 })));
  };
  shell(from, to, radius, '#b9bccb');
  // A dark rim, where the lashes of other animals are.
  const [rimFrom, rimTo] = from > 0 ? [from - 1, from + 7] : [to - 7, to + 1];
  shell(rimFrom, rimTo, radius + 0.006, '#2a2830');
  return lid;
};

/** The painted eye is a flat oval. This one has a wide pupil for the night, fibres and a dark ring. */
const IRIS = /* glsl */ `#include <map_fragment>
  if (vIsEye > 0.5) {
    vec3 place = normalize(vEye);
    float angle = acos(clamp(dot(place, normalize(vec3(0.1, -1.0, 0.0))), -1.0, 1.0));
    float around = atan(place.z, place.x - 0.1);
    float fibres = 0.5 + 0.25 * sin(around * 43.0 + sin(around * 9.0) * 2.0) + 0.25 * sin(around * 71.0 + angle * 9.0);
    vec3 iris = mix(vec3(0.62, 0.2, 0.01), vec3(0.95, 0.55, 0.03), smoothstep(0.42, 0.72, angle));
    iris *= 0.78 + 0.3 * fibres;
    iris *= 1.0 - 0.88 * smoothstep(0.86, 1.08, angle);
    // The upper lid shades the ball.
    iris *= 1.0 - 0.45 * smoothstep(0.2, 0.75, place.z);
    diffuseColor.rgb = mix(vec3(0.004, 0.004, 0.006), iris, smoothstep(0.45, 0.5, angle));
  }`;
const CATCHLIGHT = /* glsl */ `#include <emissivemap_fragment>
  if (vIsEye > 0.5) totalEmissiveRadiance += vec3(0.75, 0.86, 1.0) * smoothstep(0.982, 0.992, dot(normal, normalize(vec3(-0.4, 0.46, 0.8))));`;
/** How far the upper lids hang at rest, and how much lower they are on the outside. */
const REST = 15 * DEGREE;
const SLANT = 9 * DEGREE;

export function createEyes(eyes: SkinnedMesh, head: Object3D) {
  const look = { value: new Matrix3() };
  const material = eyes.material as MeshStandardMaterial;
  material.roughness = 0.12;
  material.onBeforeCompile = (shader) => {
    shader.uniforms.look = look;
    const centre = `vec3(sign(position.x) * ${EYE.x.toFixed(2)}, ${EYE.y.toFixed(2)}, ${EYE.z.toFixed(2)})`;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nuniform mat3 look;\nvarying vec3 vEye;\nvarying float vIsEye;')
      .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>\nif (distance(position, ${centre}) < 1.0) objectNormal = look * objectNormal;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        // The claws belong to the same mesh and must not follow the gaze.
        vEye = position - ${centre};
        vIsEye = step(length(vEye), 1.0);
        if (vIsEye > 0.5) transformed = ${centre} + look * vEye;
        vEye.x *= sign(position.x);`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vEye;\nvarying float vIsEye;')
      .replace('#include <map_fragment>', IRIS)
      .replace('#include <emissivemap_fragment>', CATCHLIGHT);
  };

  // Everything inside moves with the head, but is measured in the bind pose.
  const socket = new Group();
  socket.matrixAutoUpdate = false;
  socket.matrix.copy(eyes.skeleton.boneInverses[eyes.skeleton.bones.findIndex((bone) => bone === head)]!);
  head.add(socket);
  const lids = [1, -1].map((side) => {
    const upper = createLid(0.565, 62, 165);
    const lower = createLid(0.555, -165, -62);
    for (const lid of [upper, lower]) {
      lid.position.set(side * EYE.x, EYE.y, EYE.z);
      socket.add(lid);
    }
    return { upper, lower };
  });

  const rotation = new Matrix4();
  const angles = new Euler(0, 0, 0, 'ZXY');
  return {
    /** @param blink 0 = open, 1 = closed */
    set({ yaw, pitch }: { yaw: number; pitch: number }, blink: number) {
      look.value.setFromMatrix4(rotation.makeRotationFromEuler(angles.set(pitch, 0, yaw)));
      lids.forEach(({ upper, lower }, i) => {
        // The upper lid follows the gaze a little.
        upper.rotation.x = MathUtils.lerp(REST + pitch * 0.6, 92 * DEGREE, blink);
        upper.rotation.y = (i ? 1 : -1) * SLANT * (1 - blink);
        lower.rotation.x = -34 * DEGREE * blink;
      });
    },
  };
}
