import { DoubleSide, ShaderMaterial } from 'three';
import { COMMON, GRAIN, HEAVENS, PAGE, type Uniforms } from './light';
import { UNPACK } from './pack';

/** How far the doors swing, and where they hang, to each side of the middle. */
export const DOORS_OPEN = 1.85;
export const HINGE = 2.2;

/** Places in the hall. Its model lies in the middle of the numbers that a short can hold. */
const PLACE = /* glsl */ `
  uniform vec3 origin;
  varying vec3 vPlace;
  void placed() {
    vec4 world = modelMatrix * vec4(position, 1.0);
    vPlace = world.xyz - origin;
    gl_Position = projectionMatrix * viewMatrix * world;
  }`;

/**
 * Everything that stands still.
 * @param from `END`: the picture taken from the seat, `OWN`: one with texture coordinates, or both, one fading into the other
 */
export const createStone = (uniforms: Uniforms, own: Record<string, { value: unknown }>, from: string[]) =>
  new ShaderMaterial({
    side: DoubleSide,
    defines: Object.fromEntries(from.map((name) => [name, ''])),
    uniforms: { ...uniforms, ...own },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      varying vec3 vOwn;
      ${PLACE}
      void main() {
        #ifdef OWN
          vUv = uv;
        #endif
        vOwn = mat3(modelMatrix) * position;
        placed();
      }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D warmMap, warmMapTint, nightMap, nightMapTint, otherMap, warmEnd, warmEndTint, nightEnd, nightEndTint, otherEnd, grainMap, glimmer;
      uniform vec4 end;
      uniform vec3 seat, cupLeft, cupRight, sparkLight, sparkFrom;
      uniform float cupStrength, doors;
      varying vec3 vPlace, vOwn;
      varying vec2 vUv;
      ${COMMON}
      ${HEAVENS}
      ${PAGE}
      ${UNPACK}

      void main() {
        vec3 warm, night, other;
        float shade = 1.0;
        // Half the width between the doors.
        float turn = min(doors * ${DOORS_OPEN}, 1.57), gap = ${HINGE} * (1.0 - cos(turn));
        vec3 normal = normalize(cross(dFdx(vOwn), dFdy(vOwn)));
        #ifdef OWN
          warm = unpacked(warmMap, warmMapTint, vUv);
          night = unpacked(nightMap, nightMapTint, vUv);
          other = unpacked(otherMap, vUv);
          // From close by the stone shows its grain.
          vec3 faces = abs(normal);
          vec2 on = faces.y > max(faces.x, faces.z) ? vOwn.xz : faces.x > faces.z ? vOwn.zy : vOwn.xy;
          // The panels along the walls are of oak too, but not the piers between them.
          if (faces.x > 0.5 && abs(vPlace.x) > 6.6 && vPlace.y < 2.7 && abs(mod(vPlace.z, 6.0) - 3.0) < 2.5) on.y *= 0.07;
          float grain = (0.62 + 0.76 * texture2D(grainMap, on * 1.3).r) * (0.84 + 0.32 * texture2D(grainMap, on * 0.31 + 0.4).r);
          // We never come close to the plinth and what stands behind it.
          grain = mix(1.0, grain, smoothstep(-39.0, -32.0, vPlace.z));
          warm *= grain;
          night *= grain;
        #endif
        #ifdef END
          vec3 way = vPlace - seat;
          vec2 tangent = way.xy / max(-way.z, 0.5);
          vec2 at = tangent * end.xy + end.zw;
          #ifdef OWN
            float inside = smoothstep(0.69, 0.60, abs(tangent.x)) * smoothstep(-0.71, -0.62, tangent.y) * step(way.z, -0.6);
            // The floor mirrors what is seen from there and from nowhere else.
            float near = vPlace.y < 0.5 ? smoothstep(9.0, 3.0, distance(viewer, seat)) : 1.0;
            inside *= near;
            warm *= mix(vec3(0.30, 0.34, 0.39), vec3(1.0), near);
            warm = mix(warm, unpacked(warmEnd, warmEndTint, at), inside);
            night = mix(night, unpacked(nightEnd, nightEndTint, at), inside);
            other = mix(other, unpacked(otherEnd, at), inside);
          #else
            warm = unpacked(warmEnd, warmEndTint, at);
            night = unpacked(nightEnd, nightEndTint, at);
            other = unpacked(otherEnd, at);
          #endif
          // Darkens the wall behind the cup.
          vec2 core = vec2(tangent.x / 0.13, (tangent.y - 0.10) / 0.17);
          shade = 1.0 - 0.75 * exp(-pow(dot(core, core), 1.3));
        #endif

        #ifdef OUTSIDE
          // Whatever happens to the candles, the fires out here burn on.
          float alive = 0.86 + 0.28 * noise(vec2(time * 3.0, vPlace.x * 0.3 + vPlace.z * 0.2));
          // The fires reach the carving above the doors too. The night is as blue as on the castle around it.
          vec3 light = warm * vec3(4.2, 4.5, 4.2) * alive * (1.0 + 1.6 * smoothstep(3.0, 7.0, vPlace.y) * smoothstep(13.0, 9.0, vPlace.y)) + night * vec3(1.3, 1.75, 2.7);
          // Light falls through the gap between the doors and widens into the court.
          float ahead = max(vPlace.z, 0.0);
          light += vec3(1.0, 0.50, 0.15) * other.r * 2.6 * min(gap * 2.0, 1.0) * smoothstep(-2.0, 7.0, viewer.z) * smoothstep(gap + 0.2 + 0.30 * ahead, gap + 0.10 * ahead - 0.1, abs(vPlace.x));
        #else
          float alive = candlelight(-vPlace.z, 0.16) * (0.94 + 0.12 * noise(vPlace.xz * 0.35 + vec2(time * 0.9, -time * 0.7)));
          vec3 light = warm * vec3(3.1, 3.3, 3.1) * alive * shade * (1.0 - 0.72 * smoothstep(3.4, 9.9, vPlace.y));
          light += night * vec3(2.3, 2.9, 2.6) * moonlight();
          light += mix(cupLeft, cupRight, smoothstep(-1.6, 1.6, vPlace.x)) * cupStrength * other.r * 5.0;
        #endif

        vec3 toSpark = sparkFrom - vPlace;
        float far = dot(toSpark, toSpark);
        light += sparkLight * other.g * (0.3 + 0.7 * max(dot(normal, toSpark) * inversesqrt(far + 0.01), 0.0)) / (1.0 + 0.03 * far);

        vec3 gaze = vPlace - viewer;
        float distance = length(gaze);
        #if defined(OWN) && !defined(END) && !defined(ROOF) && !defined(OUTSIDE)
          // The floor and its steps are darker than the walls, and of greyer stone.
          if (vPlace.y < 0.33) light = mix(vec3(dot(light, vec3(0.3, 0.6, 0.1))), light, 0.6) * vec3(0.46, 0.52, 0.60);
          // Seen from outside, the floor behind the doors is as golden as the glow above it. In front of them it is so only where the light falls through.
          if (vPlace.y < 0.02) {
            float behind = -vPlace.z * cos(turn) - (${HINGE} - abs(vPlace.x)) * sin(turn);
            float gold = max(smoothstep(0.0, 0.3, behind), smoothstep(gap + 0.3, gap - 0.1, abs(vPlace.x)) * min(gap * 2.0, 1.0));
            light += vec3(1.0, 0.52, 0.17) * 0.8 * gold * smoothstep(-8.0, -1.0, vPlace.z) * smoothstep(1.5, 7.0, viewer.z);
          }
          // Worn stone mirrors the flames above it, drawn out towards us.
          if (vPlace.y < 0.02 && normal.y > 0.9) {
            // Every slab is tilted a little. Its baked shade serves as the random value.
            vec2 tilt = vec2(other.g - 0.35, noise(vPlace.xz * 9.0) - 0.5) * vec2(0.10, 0.03);
            vec3 back = vec3(gaze.x, -gaze.y, gaze.z) / distance + vec3(tilt.x, 0.0, tilt.y);
            float mirror = (0.03 + 0.8 * pow(max(1.0 - back.y, 0.0), 5.0)) * smoothstep(0.02, 0.3, other.g);
            float glow = 0.0;
            for (float high = 3.0; high < 12.0; high += 1.6) {
              vec2 there = vPlace.xz + back.xz / back.y * high;
              glow += texture2D(glimmer, vec2(there.x / 14.0 + 0.5, -there.y / 48.0)).r * candlelight(-there.y, 0.05);
            }
            light += vec3(0.80, 0.46, 0.22) * (0.65 * glow + 0.5 * alive) * mirror * 1.1;
            vec2 cup = vPlace.xy + back.xy * (vPlace.z + 38.0) / max(-back.z, 0.1);
            light += mix(cupLeft, cupRight, 0.5) * cupStrength * mirror * 2.0 * exp(-cup.x * cup.x * 1.6 - (cup.y - 2.7) * (cup.y - 2.7) * 0.16);
          }
        #endif

        #ifndef OUTSIDE
          // Smoke of all these candles.
          light = mix(light, WARM * 0.035 * alive + vec3(0.010, 0.030, 0.045) * moonlight(), 1.0 - exp(-distance * 0.012));
        #endif
        #if !defined(ROOF) && !defined(OUTSIDE)
          // The walls fade into the night sky.
          #ifdef END
            float lost = smoothstep(10.7, 12.5, vPlace.y);
          #else
            float lost = smoothstep(10.2, 11.2, vPlace.y);
          #endif
          if (lost > 0.0) light = mix(light, heavens(gaze), lost);
        #endif
        light *= page();
        // Under the lower texts the floor runs into the dark, before its step can draw a line there, and the tables with it.
        light *= 1.0 - texts * smoothstep(-35.2, -33.2, vPlace.z) * smoothstep(2.2, 0.8, vPlace.y);

        float alpha = 1.0;
        #ifdef ROOF
          // The roof timbers fade into the sky.
          alpha = 1.0 - smoothstep(10.5, 15.5, vPlace.y);
        #endif
        #ifdef OUTSIDE
          // The last steps fade out at the paving of the court.
          alpha *= smoothstep(-3.0, -2.2, vPlace.y);
        #endif
        gl_FragColor = vec4(film(light), alpha);
        #include <colorspace_fragment>
        ${GRAIN}
      }`,
  });

/**
 * The carved doors. Their pictures keep colour, relief and light apart, so the carving answers to the flicker of each fire,
 * to the owl passing before it, and to the light of the hall when it turns.
 * @param side -1 for the left leaf, which mirrors the right one
 */
export const createWood = (uniforms: Uniforms, own: Record<string, { value: unknown }>, side: number) =>
  new ShaderMaterial({
    side: DoubleSide,
    transparent: true,
    uniforms: { ...uniforms, ...own, side: { value: side } },
    vertexShader: /* glsl */ `
      uniform vec3 middle;
      varying vec2 vUv;
      varying vec3 vClosed, vAcross, vOut;
      ${PLACE}
      void main() {
        vUv = uv;
        vClosed = position * length(modelMatrix[0]) + middle;
        vAcross = normalize(modelMatrix[0].xyz);
        vOut = normalize(modelMatrix[2].xyz);
        placed();
      }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D colourMap, reliefMap, lightMap, grainMap;
      uniform vec3 owl;
      uniform vec4 spread;
      uniform float side, split, doors;
      varying vec2 vUv;
      varying vec3 vPlace, vClosed, vAcross, vOut;
      ${COMMON}
      ${PAGE}
      const float HIGH = 0.16;

      /** How much light gets past the carving, seen along the leaf: 1 is unobstructed, 0 is in shadow. */
      float open(vec3 way, float height) {
        vec2 step = way.xy * vec2(side, -1.0) * (vUv.x < split ? spread.xy : spread.zw);
        float free = 1.0;
        for (float i = 1.0; i < 7.0; i += 1.0) {
          float far = 0.0034 * i * (i + 1.0);
          float above = texture2D(reliefMap, vUv + step * far).b * HIGH - height - way.z * far;
          free = min(free, 1.0 - above / (0.22 * far + 0.004));
        }
        return clamp(free, 0.0, 1.0);
      }

      void main() {
        vec3 wood = texture2D(colourMap, vUv).rgb;
        vec3 relief = texture2D(reliefMap, vUv).rgb;
        vec2 fires = texture2D(lightMap, vUv).rb;
        if (side < 0.0) fires = fires.yx;
        vec3 face = vec3((relief.xy * 2.0 - 1.004) * vec2(side, 1.0), 0.0);
        face.z = sqrt(max(1.0 - dot(face.xy, face.xy), 0.03));
        face = normalize(face);
        // Open, a leaf shows how thick it is. There the wood beside the rim is folded around it.
        vec3 turned = face, facet = normalize(cross(dFdx(vClosed), dFdy(vClosed)));
        if (abs(facet.z) < 0.05) {
          vec2 away = normalize(facet.xy * sign(dot(facet.xy, vClosed.xy - vec2(side * 0.9, 3.0))));
          float tilt = dot(face.xy, away);
          turned = vec3(away * face.z + face.xy - away * tilt, tilt);
        }
        vec3 normal = vAcross * turned.x + vec3(0.0, turned.y, 0.0) + vOut * turned.z;
        vec3 toUs = viewer - vPlace;
        float distance = length(toUs);
        toUs /= distance;
        // Up close the wood shows pores and wear.
        vec2 on = vec2(vClosed.x + vClosed.z, vClosed.y);
        wood *= (0.88 + 0.24 * texture2D(grainMap, on * vec2(1.3, 0.11)).r) * (0.70 + 0.60 * noise(on * vec2(3.1, 1.7)));

        // The night, and what the stone around them throws back.
        vec3 light = vec3(0.10, 0.085, 0.085) * smoothstep(-0.2, 0.55, relief.b), shine = vec3(0.0);
        for (float at = -1.0; at < 2.0; at += 2.0) {
          // Each fire flickers on its own.
          vec3 dance = vec3(noise(vec2(time * 3.7, at * 7.0)), noise(vec2(time * 4.9, at * 13.0)), 0.5) - 0.5;
          vec3 fire = vec3(at * 3.6, 2.6, 3.0);
          vec3 was = normalize(fire - vClosed), now = normalize(fire + dance * vec3(1.1, 1.3, 0.0) - vPlace);
          float lit = (at < 0.0 ? fires.x : fires.y) * (0.80 + 0.45 * noise(vec2(time * 2.6, at * 3.0)));
          // The picture was taken with the doors closed.
          lit *= (max(dot(normal, now), 0.0) + 0.15) / (max(dot(face, was), 0.0) + 0.15);
          // It is brightest where the beasts are.
          vec2 aside = vClosed.xy - vec2(at * 1.4, 2.6);
          lit *= 0.30 + 0.95 * exp(-dot(aside, aside) * 0.14);
          light += FIRE * lit;
          // Old varnish: a broad sheen, and a glint on every edge.
          float gloss = max(dot(normal, normalize(now + toUs)), 0.0);
          shine += FIRE * vec3(1.0, 1.25, 1.1) * lit * (0.35 * pow(gloss, 9.0) + 0.9 * pow(gloss, 44.0));
        }
        // As the doors open, they turn away from the fires.
        light *= 1.0 - 0.5 * doors;
        shine *= 1.0 - 0.5 * doors;

        vec3 toOwl = owl - vPlace;
        float off = dot(toOwl, toOwl);
        toOwl *= inversesqrt(off);
        vec3 along = vec3(dot(toOwl, vAcross), toOwl.y, dot(toOwl, vOut));
        float cold = 1.0 / (0.6 + off);
        vec3 silver = vec3(0.0);
        if (along.z > 0.0) {
          cold *= open(along, relief.b * HIGH);
          light += MOON * cold * max(dot(normal, toOwl), 0.0);
          float gloss = max(dot(normal, normalize(toOwl + toUs)), 0.0);
          silver = MOON * cold * (0.35 * pow(gloss, 9.0) + pow(gloss, 44.0));
        }

        // Once they turn, the candles of the hall graze them.
        vec3 toHall = normalize(vec3(-0.4 * vPlace.x, 3.4, -6.0) - vPlace);
        float gold = smoothstep(0.02, 0.5, doors) * GLOW;
        light += WARM * vec3(1.0, 1.25, 1.5) * gold * max(dot(normal, toHall) + 0.06, 0.0);
        shine += WARM * vec3(1.0, 1.25, 1.5) * gold * pow(max(dot(normal, normalize(toHall + toUs)), 0.0), 20.0);

        // Iron fittings are recognised by their grey colour. They get less diffuse and more reflected light.
        float iron = smoothstep(0.74, 0.62, (wood.r - wood.b) / wood.r);
        light = wood * light * (1.0 - 0.45 * iron) + ((0.03 + 0.55 * wood) * shine + 0.055 * silver) * (1.0 + 2.5 * iron);
        // In the clear air before the front the smoke thickens no further.
        light = mix(light, vec3(0.010, 0.030, 0.045) * moonlight(), 1.0 - exp(-min(distance, 8.0) * 0.012));
        light *= page();
        gl_FragColor = vec4(film(light), 1.0);
        #include <colorspace_fragment>
        ${GRAIN}
      }`.replace(/FIRE|MOON|GLOW/g, (name) => ({ FIRE: 'vec3(2.0, 1.02, 0.34)', MOON: 'vec3(0.9, 1.75, 2.9)', GLOW: '1.1' })[name]!),
  });
