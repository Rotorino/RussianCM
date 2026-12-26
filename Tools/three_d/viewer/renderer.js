import {color} from './math.js';
import {Terrain} from './terrain.js';
import {outdoorParts} from './outdoor-appearance.js';
import {ellipsoidGeometry, cylinderGeometry, wedgeGeometry, slantedGeometry, foliageGeometry} from './primitives.js';

const vertexSource = `#version 300 es
precision highp float;
layout(location=0) in vec3 aPosition;
layout(location=1) in vec3 aNormal;
layout(location=2) in vec3 iCenter;
layout(location=3) in vec3 iSize;
layout(location=4) in vec2 iRotation;
layout(location=5) in vec4 iColor;
layout(location=6) in float iPickId;
layout(location=7) in vec4 iSurfaceRect;
layout(location=8) in float iSurfaceAxis;
layout(location=9) in float iSurfaceVScale;
layout(location=10) in vec2 iPitch;
layout(location=11) in vec4 iStainClip;
layout(location=12) in vec2 iTreadRotation;
uniform mat4 uViewProjection;
uniform bool uOutdoor;
out vec3 vNormal;
out vec3 vWorld;
// CMU14 - sample depth inside curved planter backing triangles.
#ifdef PLANT_BACKING
centroid out vec2 vClipDepth;
#endif
out vec4 vColor;
flat out uint vPickId;
flat out int vUnshaded;
flat out int vMineralLight;
flat out vec4 vSurfaceRect;
flat out vec4 vStainClip;
out vec2 vSurfaceUV;
void main() {
    mat2 rotation = mat2(iRotation.x, iRotation.y, -iRotation.y, iRotation.x);
    vec3 point = uOutdoor && mod(iSurfaceAxis,4.0) == 2.0 ? aPosition.xzy : aPosition;
    vec3 local = point * iSize;
    local.xz = mat2(iPitch.x, iPitch.y, -iPitch.y, iPitch.x) * local.xz;
    local.xy = rotation * local.xy;
    vWorld = local + iCenter;
    vec3 normal = normalize(aNormal / iSize);
    normal.xz = mat2(iPitch.x, iPitch.y, -iPitch.y, iPitch.x) * normal.xz;
    vNormal = vec3(rotation * normal.xy, normal.z);
    vColor = iColor;
    vPickId = uint(iPickId + 0.5);
    vSurfaceRect = iSurfaceRect;
    vStainClip = iStainClip;
    float axis = mod(iSurfaceAxis, 4.0);
    vMineralLight = int(floor(iSurfaceAxis / 32.0));
    float mode = mod(iSurfaceAxis, 32.0);
    vUnshaded = mode >= 24.0 ? 3 : (mode >= 16.0 ? 2 : (mode >= 8.0 ? 1 : 0));
    if (vUnshaded == 2) vNormal = vec3(0,0,1);
    vSurfaceUV = vec2(aPosition.x + 0.5, 1.0 - (aPosition.z + 0.5) * iSurfaceVScale);
    if (axis > 1.5 && axis < 2.5) vSurfaceUV = vec2(point.x + 0.5, 0.5 - point.y);
    if (axis > 2.5) vSurfaceUV.x = 0.5 - aPosition.y;
    // CMU14 prior: if (vMineralLight == 3) vSurfaceUV = iSurfaceRect.zw + 32.0*vec2(local.x, -local.y);
    if (vMineralLight == 3 || vMineralLight == 5) vSurfaceUV = iSurfaceRect.zw + 32.0*vec2(local.x, -local.y);
    // CMU14 - fitted vine runs sample their own local X axis before entity rotation.
    if (vMineralLight == 6) {
        vMineralLight = 5;
        vSurfaceUV = iSurfaceRect.zw + 32.0*point.xy*iSize.xy*vec2(1.0,-1.0);
    }
    if (uOutdoor && iStainClip.w < 0.0) {
        vec2 localXY = (vSurfaceUV-0.5) * iStainClip.zw;
        vec2 offset = mat2(iTreadRotation.x,iTreadRotation.y,-iTreadRotation.y,iTreadRotation.x) * localXY;
        vSurfaceUV = iStainClip.xy + vec2(offset.x,-offset.y);
    }
    if (mod(iSurfaceAxis, 8.0) > 3.5) vSurfaceUV.x = 1.0 - vSurfaceUV.x;
    gl_Position = uViewProjection * vec4(vWorld, 1.0);
// CMU14 - sample depth inside curved planter backing triangles.
#ifdef PLANT_BACKING
    vClipDepth = gl_Position.zw;
#endif
}`;

const fragmentSource = `#version 300 es
precision highp float;
precision highp int;
in vec3 vNormal;
in vec3 vWorld;
// CMU14 - sample depth inside curved planter backing triangles.
#ifdef PLANT_BACKING
centroid in vec2 vClipDepth;
#endif
in vec4 vColor;
flat in uint vPickId;
flat in int vUnshaded;
flat in int vMineralLight;
flat in vec4 vSurfaceRect;
flat in vec4 vStainClip;
in vec2 vSurfaceUV;
uniform sampler2D uSurfaces;
uniform vec2 uSurfaceSize;
uniform uint uSelected;
uniform vec3 uEye;
uniform bool uPicking;
uniform bool uOutdoor;
uniform bool uBlendSolid;
uniform bool uBehindFoam;
uniform highp sampler2D uFoamDepth;
out vec4 outputColor;
void main() {
    // CMU14 - sample depth inside curved planter backing triangles.
#ifdef PLANT_BACKING
    // A tiny curved triangle can cover an MSAA sample while its pixel center
    // falls outside the triangle. Keep its depth behind the painted leaf.
    gl_FragDepth = 0.5 * (vClipDepth.x / vClipDepth.y + 1.0);
#endif
    if (uBehindFoam && gl_FragCoord.z <= texelFetch(uFoamDepth, ivec2(gl_FragCoord.xy), 0).r) discard;
    if (uOutdoor && vStainClip.z > 0.0 && vStainClip.w >= 0.0 &&
        ((vStainClip.x > 0.0 && vSurfaceUV.x < vStainClip.x) ||
         (vStainClip.y > 0.0 && vSurfaceUV.y < vStainClip.y) ||
         (vStainClip.z < 1.0 && vSurfaceUV.x >= vStainClip.z) ||
         (vStainClip.w < 1.0 && vSurfaceUV.y >= vStainClip.w))) discard;
    vec4 surfaceColor = vec4(1.0);
    if (vSurfaceRect.z > 0.0 && (vMineralLight < 2 || vMineralLight == 4)) {
        vec2 pixel = clamp(floor(vSurfaceUV * vSurfaceRect.zw), vec2(0.0), vSurfaceRect.zw - 1.0);
        surfaceColor = texture(uSurfaces, (vSurfaceRect.xy + pixel + 0.5) / uSurfaceSize);
        if (!uOutdoor && (vUnshaded == 0 || (uPicking && vUnshaded == 3 && !uBlendSolid)) && surfaceColor.a < 0.5) discard;
        if (vUnshaded == 2 && surfaceColor.a >= 0.5) discard;
    }
    // Screen-door transparency preserves real depth for glass and missing-art markers.
    // It avoids ordering-dependent alpha blending across intersecting instanced cuboids.
    const float pattern[16] = float[](0., 8., 2., 10., 12., 4., 14., 6., 3., 11., 1., 9., 15., 7., 13., 5.);
    ivec2 cell = ivec2(gl_FragCoord.xy) % 4;
    float alpha = vColor.a * surfaceColor.a;
    if (alpha <= 0.0 || (!uOutdoor && !uBlendSolid && !uPicking && alpha < (pattern[cell.y * 4 + cell.x] + 0.5) / 16.0)) discard;
    if (uPicking) {
        outputColor = vec4(float(vPickId & 255u), float((vPickId >> 8u) & 255u), float((vPickId >> 16u) & 255u), 255.) / 255.;
        return;
    }
    vec3 light = normalize(vec3(-0.4, -0.6, 1.0));
    float lighting = 0.52 + 0.48 * max(0.0, dot(normalize(vNormal), light));
    vec3 shaded = vColor.rgb * surfaceColor.rgb * ((uOutdoor && vUnshaded != 2) || vUnshaded == 1 ? 1.0 : lighting);
    if (vMineralLight != 0) {
        vec2 p = clamp(floor(vSurfaceUV*vSurfaceRect.zw), vec2(0.), vSurfaceRect.zw-1.);
        ivec2 addr = ivec2(vSurfaceRect.xy + p + vec2(vSurfaceRect.z,0.));
        // CMU14 prior: if (vMineralLight == 3) addr = ivec2(vSurfaceRect.xy + clamp(floor(vSurfaceUV),vec2(0.),vec2(31.)));
        if (vMineralLight == 3 || vMineralLight == 5) addr = ivec2(vSurfaceRect.xy + clamp(floor(vSurfaceUV),vec2(0.),vec2(31.)));
        if (vMineralLight == 2) addr = ivec2(floor(vSurfaceRect.xy + vSurfaceUV*vSurfaceRect.zw));
        vec3 bytes = texelFetch(uSurfaces, addr, 0).rgb*255.;
        float dose = (bytes.r+256.*bytes.g)/65535.*exp2(bytes.b-128.);
        vec3 rgb = vColor.rgb*surfaceColor.rgb;
        vec3 linearPaint = mix(pow((rgb+.055)/1.055,vec3(2.4)),rgb/12.92,lessThanEqual(rgb,vec3(.04045)));
        vec3 ambient = mix(pow((shaded+.055)/1.055,vec3(2.4)),shaded/12.92,lessThanEqual(shaded,vec3(.04045)));
        vec3 lamp = pow((vec3(207.,245.,147.)/255.+.055)/1.055,vec3(2.4));
        vec3 incident = lamp*dose;
        // CMU14 prior: if (vMineralLight == 4) {
        if (vMineralLight == 4 || vMineralLight == 5) {
            // CMU14 prior: ivec2 stride = ivec2(int(vSurfaceRect.z),0);
            ivec2 stride = ivec2(vMineralLight == 5 ? 32 : int(vSurfaceRect.z),0);
            vec3 g = texelFetch(uSurfaces,addr+stride,0).rgb*255.;
            vec3 b = texelFetch(uSurfaces,addr+2*stride,0).rgb*255.;
            incident = vec3(dose, (g.r+256.*g.g)/65535.*exp2(g.b-128.),
                                  (b.r+256.*b.g)/65535.*exp2(b.b-128.));
        }
        vec3 radiance = ambient+linearPaint*incident;
        shaded = mix(1.055*pow(radiance,vec3(1./2.4))-.055,12.92*radiance,lessThanEqual(radiance,vec3(.0031308)));
    }
    if (vPickId == uSelected && uSelected != 0u) shaded = mix(shaded, vec3(1.0, 0.68, 0.28), 0.6);
    float fog = smoothstep(90., 260., distance(uEye, vWorld));
    outputColor = vec4(mix(shaded, vec3(0.052, 0.075, 0.084), fog * 0.8), uOutdoor || uBlendSolid ? alpha : 1.0);
}`;

function shader(gl, type, source) {
    const result = gl.createShader(type);
    gl.shaderSource(result, source);
    gl.compileShader(result);
    if (!gl.getShaderParameter(result, gl.COMPILE_STATUS)) {
        const error = gl.getShaderInfoLog(result);
        gl.deleteShader(result);
        throw new Error(`WebGL shader compilation failed: ${error}`);
    }
    return result;
}

function cube() {
    const output = [];
    const faces = [
        [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [[-1, 0, 0], [0, -1, 0], [0, 0, 1]],
        [[0, 1, 0], [0, 0, 1], [1, 0, 0]], [[0, -1, 0], [0, 0, -1], [1, 0, 0]],
        [[0, 0, 1], [1, 0, 0], [0, 1, 0]], [[0, 0, -1], [-1, 0, 0], [0, 1, 0]],
    ];
    for (const [normal, tangent, bitangent] of faces) {
        const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([u, v]) =>
            normal.map((n, i) => (n + u * tangent[i] + v * bitangent[i]) * 0.5));
        for (const index of [0, 1, 2, 0, 2, 3]) output.push(...corners[index], ...normal);
    }
    return new Float32Array(output);
}

// Transform, color, picking, atlas rectangle, projection, cutaway UV scale and local tilt.
export const INSTANCE_STRIDE = 21;

import {orderGridDecals} from './grid-decals.js';

export function appendBox(target, min, max, material, position, yaw, pickId, options = {}) {
    const vector = value => Array.isArray(value) && value.length === 3 && value.every(Number.isFinite);
    if (!vector(min) || !vector(max) || !vector(position) || !Number.isFinite(yaw) ||
        !Number.isSafeInteger(pickId) || pickId < 0 || pickId > 16777215 ||
        (options.maxHeight !== undefined && !Number.isFinite(options.maxHeight)) ||
        (options.partYaw !== undefined && (!Number.isFinite(options.partYaw) || Math.abs(options.partYaw) > 360)) ||
        (options.partPitch !== undefined && (!Number.isFinite(options.partPitch) || Math.abs(options.partPitch) > 90 || (options.partPitch !== 0 && options.surface && !options.spritePlane))) ||
        (options.alpha !== undefined && (!Number.isFinite(options.alpha) || options.alpha < 0 || options.alpha > 1))) return;
    if (options.surface && (!Array.isArray(options.surface.rect) || options.surface.rect.length !== 4 ||
        !options.surface.rect.every(Number.isFinite) || options.surface.rect.some((v,i) => i < 2 ? v < 0 : v <= 0) ||
        !['XZ','XY','YZ'].includes(options.surfaceAxis || 'XZ'))) return;
    const low = [...min], high = [...max];
    if (options.maxHeight !== undefined) high[2] = Math.min(high[2], options.maxHeight);
    const size = high.map((value, i) => value - low[i]);
    if (size.some(value => value <= 0)) return;
    const center = low.map((value, i) => (value + high[i]) / 2);
    const c = Math.cos(yaw), s = Math.sin(yaw);
    const rotation = yaw + (options.partYaw || 0) * Math.PI / 180;
    const pitch = (options.partPitch || 0) * Math.PI / 180;
    const tint = color(material, options.alpha ?? 1);
    target.push(position[0] + center[0] * c - center[1] * s, position[1] + center[0] * s + center[1] * c,
        position[2] + center[2], ...size, Math.cos(rotation), Math.sin(rotation), ...tint, pickId,
        // CMU14 - sample depth inside curved planter backing triangles.
        // CMU14 prior: ...(options.surface?.rect || [0,0,0,0]), {XZ:1,XY:2,YZ:3}[options.surfaceAxis || 'XZ'] + (options.surface?.mineralLight || 0)*32 + (options.surfaceFlipU ? 4 : 0) + (options.sourceAlpha ? 24 : options.unshaded ? 8 : options.litOutdoor ? 16 : 0),
        // CMU14 prior: ...(options.surface?.rect || [0,0,0,0]), options.plantBacking ? 0 : {XZ:1,XY:2,YZ:3}[options.surfaceAxis || 'XZ'] + (options.surface?.mineralLight || 0)*32 + (options.surfaceFlipU ? 4 : 0) + (options.sourceAlpha ? 24 : options.unshaded ? 8 : options.litOutdoor ? 16 : 0),
        ...(options.surface?.rect || [0,0,0,0]), options.plantBacking ? (options.surface?.mineralLight || 0)*32 : {XZ:1,XY:2,YZ:3}[options.surfaceAxis || 'XZ'] + (options.surface?.mineralLight || 0)*32 + (options.surfaceFlipU ? 4 : 0) + (options.sourceAlpha ? 24 : options.unshaded ? 8 : options.litOutdoor ? 16 : 0),
        size[2] / (max[2] - min[2]), Math.cos(pitch), Math.sin(pitch));
}

export class Renderer {
    constructor(canvas) {
        this.canvas = canvas;
        const gl = this.gl = canvas.getContext('webgl2', {antialias: true, alpha: false, preserveDrawingBuffer: false});
        if (!gl) throw new Error('This browser does not provide WebGL 2. Enable hardware acceleration or use a browser with WebGL 2 support.');
        // CMU14 - sample depth inside curved planter backing triangles.
        // CMU14 prior: const program = this.program = gl.createProgram();
        // CMU14 prior: const vertex = shader(gl, gl.VERTEX_SHADER, vertexSource);
        // CMU14 prior: const fragment = shader(gl, gl.FRAGMENT_SHADER, fragmentSource);
        // CMU14 prior: gl.attachShader(program, vertex);
        // CMU14 prior: gl.attachShader(program, fragment);
        // CMU14 prior: gl.linkProgram(program);
        // CMU14 prior: gl.deleteShader(vertex);
        // CMU14 prior: gl.deleteShader(fragment);
        // CMU14 prior: if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
        // CMU14 prior: this.uniforms = Object.fromEntries(['uViewProjection', 'uSelected', 'uEye', 'uPicking', 'uSurfaces', 'uSurfaceSize', 'uBehindFoam', 'uFoamDepth'].map(name => [name, gl.getUniformLocation(program, name)]));
        const {program, uniforms} = this.createProgram(false);
        this.program = program;
        this.uniforms = uniforms;
        this.plantBatches = new Map();
        this.batches = [cube(), ellipsoidGeometry(), ...['X','Y','Z'].map(cylinderGeometry), wedgeGeometry(), wedgeGeometry(true),
            slantedGeometry('X'), slantedGeometry('X',true), slantedGeometry('Y'), slantedGeometry('Y',true), foliageGeometry()].map(geometry => this.createBatch(geometry));
        this.pickFramebuffer = gl.createFramebuffer();
        this.pickColor = gl.createTexture();
        this.pickDepth = gl.createTexture();
        this.count = 0;
        this.selected = 0;
        this.width = 0;
        this.height = 0;
        gl.enable(gl.DEPTH_TEST);
        gl.depthFunc(gl.LEQUAL);
        gl.enable(gl.CULL_FACE);
        gl.cullFace(gl.BACK);
        gl.clearColor(0.052, 0.075, 0.084, 1);
        this.terrain = new Terrain(gl);
        this.outdoor = [];
        const corners = [[-.5,-.5],[.5,-.5],[.5,.5],[-.5,-.5],[.5,.5],[-.5,.5]];
        this.outdoorBatch = this.createBatch(new Float32Array(corners.flatMap(([x,z]) => [x,0,z,0,-1,0])));
        this.latticeBodies = this.createBatch(cube());
        this.stainClips = gl.createBuffer();
        this.uniforms.uOutdoor = gl.getUniformLocation(program, 'uOutdoor');
        this.uniforms.uBlendSolid = gl.getUniformLocation(program, 'uBlendSolid');
        this.surfaces = new Map();
        this.surfaceSize = [1,1];
        this.surfaceTexture = gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, this.surfaceTexture);
        gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array([255,255,255,255]));
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
    }
    // CMU14 prior: async loadSurfaces(url = '../generated/surfaces.json', decals = {}, entities = [], models = new Map()) {
    async loadSurfaces(url = '../generated/surfaces.json', decals = {}, entities = [], models = new Map(), variants = {}) {
        const response = await fetch(url);
        if (!response.ok) throw new Error(`Surface catalog request failed: ${response.status}`);
        const data = await response.json();
        this.surfaces = new Map(Object.entries(data.surfaces));
        if (!this.surfaces.size) return;
        const image = new Image();
        image.src = new URL(data.imageUrl, document.baseURI).href;
        await image.decode();
        const gl = this.gl;
        if (image.width > gl.getParameter(gl.MAX_TEXTURE_SIZE) || image.height > gl.getParameter(gl.MAX_TEXTURE_SIZE))
            // CMU14 - match the source appearance and saved marker selection.
            // CMU14 prior: throw new Error('The surface atlas exceeds this deviceâ€™s texture limit.');
            throw new Error('The surface atlas exceeds this device’s texture limit.');
        const {withDecalFrames} = await import('./grid-decals.js');
        const decalAtlas = await withDecalFrames(image, decals, this.surfaces, gl.getParameter(gl.MAX_TEXTURE_SIZE));
        const {withMineralLight, uploadSourceStrips} = await import('./glow-minerals.js');
        // CMU14 prior: const {atlas, strips} = withMineralLight(decalAtlas, entities, models, this.surfaces, gl.getParameter(gl.MAX_TEXTURE_SIZE));
        const {atlas, strips} = withMineralLight(decalAtlas, entities, models, this.surfaces, gl.getParameter(gl.MAX_TEXTURE_SIZE), variants);
        gl.bindTexture(gl.TEXTURE_2D, this.surfaceTexture);
        gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
        gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,atlas);
        uploadSourceStrips(gl, image, strips);
        this.surfaceSize = [atlas.width,atlas.height];
    }
    // CMU14 - sample depth inside curved planter backing triangles.
    createProgram(backing) {
        const gl = this.gl;
        const variant = source => backing ? source.replace('#version 300 es', '#version 300 es\n#define PLANT_BACKING') : source;
        const program = gl.createProgram();
        const vertex = shader(gl, gl.VERTEX_SHADER, variant(vertexSource));
        const fragment = shader(gl, gl.FRAGMENT_SHADER, variant(fragmentSource));
        gl.attachShader(program, vertex);
        gl.attachShader(program, fragment);
        gl.linkProgram(program);
        gl.deleteShader(vertex);
        gl.deleteShader(fragment);
        if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
        const uniforms = Object.fromEntries(['uViewProjection', 'uSelected', 'uEye', 'uPicking', 'uSurfaces', 'uSurfaceSize', 'uBehindFoam', 'uFoamDepth'].map(name => [name, gl.getUniformLocation(program, name)]));
        return {program, uniforms};
    }
    createBatch(vertices) {
        const gl = this.gl;
        const batch = {vao: gl.createVertexArray(), geometry: gl.createBuffer(), instances: gl.createBuffer(), vertices: vertices.length / 6, count: 0};
        const {vao, geometry, instances} = batch;
        gl.bindVertexArray(vao);
        gl.bindBuffer(gl.ARRAY_BUFFER, geometry);
        gl.bufferData(gl.ARRAY_BUFFER, vertices, gl.STATIC_DRAW);
        gl.enableVertexAttribArray(0);
        gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 24, 0);
        gl.enableVertexAttribArray(1);
        gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 24, 12);
        gl.bindBuffer(gl.ARRAY_BUFFER, instances);
        let offset = 0;
        for (const [location, width] of [[2, 3], [3, 3], [4, 2], [5, 4], [6, 1], [7, 4], [8, 1], [9, 1], [10, 2]]) {
            gl.enableVertexAttribArray(location);
            gl.vertexAttribPointer(location, width, gl.FLOAT, false, INSTANCE_STRIDE * 4, offset * 4);
            gl.vertexAttribDivisor(location, 1);
            offset += width;
        }
        return batch;
    }
    setGeometry(values, rounded = [], cylinders = [[],[],[]], wedges = [], reverseWedges = [], slanted = [[],[],[],[]], foliage = []) {
        const gl = this.gl;
        const groups = [values, rounded, ...cylinders, wedges, reverseWedges, ...slanted, foliage];
        // CMU14 - sample depth inside curved planter backing triangles.
        // CMU14 prior: for (const [index, data] of groups.entries()) {
        for (const batch of this.plantBatches.values()) batch.count = 0;
        for (let [index, data] of groups.entries()) {
            // Axis zero is reserved for untextured plant backs. Keep them in
            // the normal geometry stream for consumers of buildEntityGeometry.
            if ((index === 1 || index === 4) && data.length) {
                const surfaceAxis = 17;
                let first = 0;
                while (first < data.length && data[first + surfaceAxis] !== 0) first += INSTANCE_STRIDE;
                if (first < data.length) {
                    const backs = [], ordinary = new Float32Array(data.length);
                    let offset = 0;
                    for (let i = 0; i < data.length; i += INSTANCE_STRIDE) {
                        const backing = data[i + surfaceAxis] === 0;
                        for (let j = 0; j < INSTANCE_STRIDE; j++) {
                            if (backing) backs.push(data[i+j]);
                            else ordinary[offset++] = data[i+j];
                        }
                    }
                    this.plantProgram ??= this.createProgram(true);
                    if (!this.plantBatches.has(index))
                        this.plantBatches.set(index, this.createBatch(index === 1 ? ellipsoidGeometry() : cylinderGeometry('Z')));
                    const backing = this.plantBatches.get(index);
                    gl.bindBuffer(gl.ARRAY_BUFFER, backing.instances);
                    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(backs), gl.STATIC_DRAW);
                    backing.count = backs.length / INSTANCE_STRIDE;
                    data = ordinary.subarray(0, offset);
                }
            }
            const batch = this.batches[index];
            gl.bindBuffer(gl.ARRAY_BUFFER, batch.instances);
            gl.bufferData(gl.ARRAY_BUFFER, data instanceof Float32Array ? data : new Float32Array(data), gl.STATIC_DRAW);
            batch.count = data.length / INSTANCE_STRIDE;
        }
        this.count = groups.reduce((sum, data) => sum + data.length, 0) / INSTANCE_STRIDE;
    }
    resize() {
        const gl = this.gl;
        const ratio = Math.min(2, window.devicePixelRatio || 1);
        const width = Math.max(1, Math.round(this.canvas.clientWidth * ratio));
        const height = Math.max(1, Math.round(this.canvas.clientHeight * ratio));
        if (width === this.width && height === this.height) return;
        this.canvas.width = this.width = width;
        this.canvas.height = this.height = height;
        gl.bindTexture(gl.TEXTURE_2D, this.pickColor);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
        gl.bindTexture(gl.TEXTURE_2D, this.pickDepth);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.DEPTH_COMPONENT24, width, height, 0, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, null);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
        gl.bindTexture(gl.TEXTURE_2D, null);
        gl.bindFramebuffer(gl.FRAMEBUFFER, this.pickFramebuffer);
        gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.pickColor, 0);
        gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, this.pickDepth, 0);
        if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error('Could not allocate the picking depth buffer.');
        gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    }
    // CMU14 - sample depth inside curved planter backing triangles.
    bindProgram({program, uniforms}, camera, picking) {
        const gl = this.gl;
        gl.useProgram(program);
        gl.uniformMatrix4fv(uniforms.uViewProjection, false, camera.matrix(this.width / this.height));
        gl.uniform3fv(uniforms.uEye, camera.eye);
        gl.uniform1ui(uniforms.uSelected, this.selected);
        gl.uniform1i(uniforms.uPicking, picking ? 1 : 0);
        gl.activeTexture(gl.TEXTURE1);
        gl.bindTexture(gl.TEXTURE_2D, this.surfaceTexture);
        gl.uniform1i(uniforms.uSurfaces, 1);
        gl.uniform1i(uniforms.uFoamDepth, 2);
        gl.uniform2fv(uniforms.uSurfaceSize, this.surfaceSize);
        gl.activeTexture(gl.TEXTURE0);
    }
    draw(camera, picking = false, seconds = performance.now() / 1000) {
        const gl = this.gl;
        this.resize();
        gl.bindFramebuffer(gl.FRAMEBUFFER, picking ? this.pickFramebuffer : null);
        gl.viewport(0, 0, this.width, this.height);
        gl.clearColor(...(picking ? [0, 0, 0, 1] : [0.052, 0.075, 0.084, 1]));
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        this.terrain.draw(camera.matrix(this.width / this.height), picking);
        // CMU14 - sample depth inside curved planter backing triangles.
        // CMU14 prior: gl.useProgram(this.program);
        // CMU14 prior: gl.uniformMatrix4fv(this.uniforms.uViewProjection, false, camera.matrix(this.width / this.height));
        // CMU14 prior: gl.uniform3fv(this.uniforms.uEye, camera.eye);
        // CMU14 prior: gl.uniform1ui(this.uniforms.uSelected, this.selected);
        // CMU14 prior: gl.uniform1i(this.uniforms.uPicking, picking ? 1 : 0);
        // CMU14 prior: gl.activeTexture(gl.TEXTURE1);
        // CMU14 prior: gl.bindTexture(gl.TEXTURE_2D, this.surfaceTexture);
        // CMU14 prior: gl.uniform1i(this.uniforms.uSurfaces, 1);
        // CMU14 prior: gl.uniform1i(this.uniforms.uFoamDepth, 2);
        // CMU14 prior: gl.uniform2fv(this.uniforms.uSurfaceSize, this.surfaceSize);
        // CMU14 prior: gl.activeTexture(gl.TEXTURE0);
        this.bindProgram(this, camera, picking);
        if (picking) gl.disable(gl.DITHER);
        // Printed cutouts can reveal the exit face at oblique angles.
        gl.disable(gl.CULL_FACE);
        for (const batch of this.batches) {
            gl.bindVertexArray(batch.vao);
            gl.drawArraysInstanced(gl.TRIANGLES, 0, batch.vertices, batch.count);
        // CMU14 - sample depth inside curved planter backing triangles.
        }
        if (this.plantProgram) {
            if (!picking) this.bindProgram(this.plantProgram, camera, false);
            for (const batch of this.plantBatches.values()) {
                if (!batch.count) continue;
                gl.bindVertexArray(batch.vao);
                gl.drawArraysInstanced(gl.TRIANGLES, 0, batch.vertices, batch.count);
            }
            if (!picking) gl.useProgram(this.program);
        }
        this.drawOutdoor(camera, picking, seconds);
        gl.enable(gl.CULL_FACE);
        if (picking) gl.enable(gl.DITHER);
    }
    drawOutdoor(camera, picking, seconds) {
        if (!this.outdoor.length) return;
        const gl = this.gl, eye = camera.eye, target = camera.target;
        const rightYaw = Math.atan2(eye[0] - target[0], target[1] - eye[1]);
        const distance = p => (p[0]-eye[0])*(target[0]-eye[0]) + (p[1]-eye[1])*(target[1]-eye[1]) + (p[2]-eye[2])*(target[2]-eye[2]);
        const values = [];
        const latticeBodies = [];
        const roundedShrubs = [];
        const blendSolids = [];
        const ordered = this.outdoor.map(({entity,model,directions,stainComposite,blendSolid,foam}) => {
            const position = entity.position.map((v,i) => v + (entity.renderOffset?.[i] || 0));
            if (entity.sourceOffset) {
                position[0] += entity.sourceOffset[0];
                position[1] += entity.sourceOffset[1];
            }
            let sourceRoll = 0;
            if (directions) {
                const count = directions.length;
                const relative = (entity.yaw ?? 0) - rightYaw;
                const quarter = Math.PI / 2;
                const positive = (relative % (2*Math.PI) + 2*Math.PI) % (2*Math.PI);
                const smoke = count === 4 && entity.outdoorPresentation === 'source atmosphere';
                const bias = smoke ? (.5 - Math.floor(positive / quarter) % 2) * .05 : 0;
                const step = Math.round((relative + bias) / (2*Math.PI / count));
                if (smoke) sourceRoll = (relative - step * quarter) * 180 / Math.PI;
                const index = ((step % count) + count) % count;
                model = directions[(count === 8 ? [0,4,2,6,1,7,3,5] : [0,2,1,3])[index]] ?? model;
            }
            return {entity,model,position,sourceRoll,stainComposite,blendSolid,foam,depth:distance(position)};
        }).sort((a,b) => b.depth-a.depth || (a.entity.decalZIndex || 0) - (b.entity.decalZIndex || 0));
        orderGridDecals(ordered);
        // Same-center floor stamps share draw depth and screen bounds.
        // Preserve Clyde's UID tie break even when region records arrive reversed.
        const floorStamps = new Map();
        ordered.forEach(({entity,position,model}, i) => {
            if (entity.outdoorPresentation !== 'mapped floor decal' ||
                !entity.prototype?.includes('ObjEffectDecal')) return;
            const part = model.parts[0];
            const key = JSON.stringify([entity.level,position,part.min.slice(0,2),part.max.slice(0,2)]);
            if (!floorStamps.has(key)) floorStamps.set(key,[]);
            floorStamps.get(key).push(i);
        });
        for (const slots of floorStamps.values()) {
            if (slots.length < 2) continue;
            const layers = slots.map(i=>ordered[i]).sort((a,b)=>a.entity.id-b.entity.id);
            slots.forEach((slot,i)=>ordered[slot]=layers[i]);
        }
        // Mesh and Charon shadows are translucent boxes. Draw the lower layer first even
        // when the saved group order or an off-centre camera reverses their pivots.
        const shadows = [];
        ordered.forEach(({entity},i) => {
            if (['grass shadow','lava border shadow','mesh shadow'].includes(entity.outdoorPresentation))
                shadows.push(i);
        });
        if (shadows.length > 1) {
            const height = item => item.position[2] + item.model.parts[0].max[2];
            const layers = shadows.map(i=>ordered[i]).sort((a,b)=>height(a)-height(b));
            shadows.forEach((slot,i)=>ordered[slot]=layers[i]);
        }
        const deckLayers = new Map();
        ordered.forEach(({entity},i) => {
            if (!['Hunter deck transparency','unshaded Hunter glow'].includes(entity.outdoorPresentation)) return;
            if (!deckLayers.has(entity.level)) deckLayers.set(entity.level,[]);
            deckLayers.get(entity.level).push(i);
        });
        for (const slots of deckLayers.values()) {
            const layers = slots.map(i=>ordered[i]).sort((a,b)=>
                Number(a.entity.outdoorPresentation==='Hunter deck transparency')-Number(b.entity.outdoorPresentation==='Hunter deck transparency'));
            slots.forEach((slot,i)=>ordered[slot]=layers[i]);
        }
        const stainGroups = new Map();
        ordered.forEach(({entity,position}, i) => {
            if (entity.stainStackRank == null) return;
            const key = JSON.stringify([entity.level,position,entity.renderYaw]);
            if (!stainGroups.has(key)) stainGroups.set(key,[]);
            stainGroups.get(key).push(i);
        });
        for (const group of stainGroups.values()) {
            const layers = group.map(i=>ordered[i]).sort((a,b)=>a.entity.stainStackRank-b.entity.stainStackRank);
            const top = layers[layers.length-1];
            if (!picking && top.stainComposite && layers.length === top.entity.stainStackSize &&
                layers.every(layer => layer.stainComposite === top.stainComposite)) {
                for (const layer of layers) layer.skip = layer !== top;
                top.model = top.stainComposite;
            }
            group.forEach((i,n)=>ordered[i]=layers[n]);
        }
        const clips = [];
        for (const {entity,model,position,sourceRoll,skip,blendSolid,foam} of ordered) {
            if (skip || foam || (picking && entity.outdoorPresentation === 'grass shadow')) continue;
            let yaw = ['source atmosphere','saved garden flamingo'].includes(entity.outdoorPresentation)
                ? rightYaw : entity.renderYaw ?? entity.yaw ?? 0;
            if (entity.decalGridYaw != null)
                yaw -= Math.round((entity.decalGridYaw - rightYaw) / (Math.PI/2)) * (Math.PI/2);
            for (const part of outdoorParts(entity, model, seconds)) {
                let low = part.min, high = part.max;
                // CMU14 - match the source appearance and saved marker selection.
                // CMU14 prior: if (entity.outdoorPresentation === 'animated alien bush') {
                // CMU14 - colored flower geometry shares the opaque foliage pass.
                if (entity.outdoorPresentation === 'potted flower' || entity.outdoorPresentation === 'animated alien bush') {
                    appendBox(part.shape === 'Ellipsoid' ? roundedShrubs : latticeBodies,
                        low, high, part.color, position, yaw, entity._pickId,
                        // CMU14 prior: {surface:this.surfaces.get(part.surface), surfaceAxis:part.surfaceAxis, sourceAlpha:!!part.surface});
                        {surface:entity.mineralSurfaces?.get(part.surface || part.label) ?? this.surfaces.get(part.surface),
                            surfaceAxis:part.surfaceAxis, sourceAlpha:!!part.surface});
                    continue;
                }
                const borderShadow = entity.outdoorPresentation === 'lava border shadow' || entity.outdoorPresentation === 'mesh shadow';
                if ((borderShadow || entity.outdoorPresentation === 'ashrose edge') && picking) continue;
                if (borderShadow || entity.outdoorPresentation === 'grass shadow' || entity.outdoorPresentation === 'ashrose edge' || entity.outdoorPresentation === 'landing sign details' ||
                    entity.outdoorPresentation === 'animated landing sign' && part.label === 'Translucent source details') {
                    appendBox(blendSolids, low, high, part.color, position, yaw, entity._pickId,
                        {surface:entity.mineralSurfaces?.get(borderShadow ? part.label : part.surface) || this.surfaces.get(part.surface),surfaceAxis:part.surfaceAxis,sourceAlpha:true});
                    continue;
                }
                if (entity.outdoorPresentation === 'planet water waves' || entity.outdoorPresentation === 'overhead cobweb' || entity.outdoorPresentation === 'fountain stream' || entity.outdoorPresentation === 'animated landing sign' ||
                    entity.outdoorPresentation === 'bonfire' || entity.outdoorPresentation === 'emerald medal') {
                    appendBox(latticeBodies, low, high, part.color, position, yaw, entity._pickId,
                        {surface:entity.mineralSurfaces?.get(part.surface) || this.surfaces.get(part.surface),
                         surfaceAxis:part.surfaceAxis,partYaw:part.yaw,partPitch:part.pitch,sourceAlpha:entity.outdoorPresentation === 'overhead cobweb' || entity.outdoorPresentation === 'planet water waves'});
                    continue;
                }
                if (blendSolid) {
                    appendBox(blendSolids, low, high, part.color, position, yaw, entity._pickId,
                        {surface:this.surfaces.get(part.surface),surfaceAxis:part.surfaceAxis});
                    continue;
                }
                if (entity.outdoorPresentation === 'floating root lattice') {
                    appendBox(latticeBodies, low, high, part.color, position, yaw, entity._pickId,
                        {surface:this.surfaces.get(part.surface), surfaceAxis:part.surfaceAxis});
                    if (!part.surface) continue;
                }
                const deckCover = entity.outdoorPresentation === 'Hunter deck transparency';
                if (deckCover) low = [low[0],low[1],high[2]-.00001];
                const start = values.length;
                if (part.stainUV) {
                    // Give all fragments the source quad's vertices so interpolation
                    // and nearest-texel selection agree on both sides of every split.
                    const [u0,v0,u1,v1] = part.stainUV;
                    const w = (high[0]-low[0])/(u1-u0), h = (high[1]-low[1])/(v1-v0);
                    low = [low[0]-u0*w,low[1]-(1-v1)*h,low[2]];
                    high = [low[0]+w,low[1]+h,high[2]];
                }
                appendBox(values, low, high, entity.decalTint ?? part.color, position, yaw, entity._pickId,
                    {surface:entity.mineralSurfaces?.get(part.surface) || this.surfaces.get(part.surface), surfaceAxis:part.surfaceAxis, partYaw:part.yaw, partPitch:sourceRoll, spritePlane:entity.outdoorPresentation === 'source atmosphere',
                        surfaceFlipU:part.surfaceFlipU,litOutdoor:deckCover || entity.outdoorPresentation === 'floating root lattice'});
                if (part.stainUV && values.length > start)
                    clips.push([start/INSTANCE_STRIDE,part.stainUV]);
                if (part.treadUV && values.length > start) {
                    const [u,v,w,h,angle] = part.treadUV;
                    clips.push([start/INSTANCE_STRIDE,[u,v,w,-h,Math.cos(angle),Math.sin(angle)]]);
                }
            }
        }
        if (roundedShrubs.length && !this.roundedShrubBatch)
            this.roundedShrubBatch = this.createBatch(ellipsoidGeometry());
        for (const [parts, batch] of [[latticeBodies, this.latticeBodies], [roundedShrubs, this.roundedShrubBatch]]) {
            if (!parts.length) continue;
            gl.bindVertexArray(batch.vao);
            gl.bindBuffer(gl.ARRAY_BUFFER, batch.instances);
            gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(parts), gl.DYNAMIC_DRAW);
            gl.drawArraysInstanced(gl.TRIANGLES, 0, batch.vertices, parts.length / INSTANCE_STRIDE);
        }
        if (blendSolids.length) {
            gl.uniform1i(this.uniforms.uBlendSolid, 1);
            gl.enable(gl.CULL_FACE);
            if (!picking) {
                gl.enable(gl.BLEND);
                gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
            }
            gl.bindVertexArray(this.latticeBodies.vao);
            gl.bindBuffer(gl.ARRAY_BUFFER,this.latticeBodies.instances);
            gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(blendSolids),gl.DYNAMIC_DRAW);
            gl.drawArraysInstanced(gl.TRIANGLES,0,this.latticeBodies.vertices,blendSolids.length/INSTANCE_STRIDE);
            gl.disable(gl.CULL_FACE);
            gl.disable(gl.BLEND);
            gl.uniform1i(this.uniforms.uBlendSolid, 0);
        }
        gl.bindVertexArray(this.outdoorBatch.vao);
        gl.bindBuffer(gl.ARRAY_BUFFER, this.outdoorBatch.instances);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(values), gl.DYNAMIC_DRAW);
        if (clips.length) {
            const data = new Float32Array(6*values.length/INSTANCE_STRIDE);
            for (const [i,uv] of clips) data.set(uv,6*i);
            gl.bindBuffer(gl.ARRAY_BUFFER,this.stainClips);
            gl.bufferData(gl.ARRAY_BUFFER,data,gl.DYNAMIC_DRAW);
            gl.enableVertexAttribArray(11);
            gl.vertexAttribPointer(11,4,gl.FLOAT,false,24,0);
            gl.vertexAttribDivisor(11,1);
            gl.enableVertexAttribArray(12);
            gl.vertexAttribPointer(12,2,gl.FLOAT,false,24,16);
            gl.vertexAttribDivisor(12,1);
        } else {
            gl.disableVertexAttribArray(11);
            gl.disableVertexAttribArray(12);
        }
        const drawLayers = () => {
            if (!values.length) return;
            gl.bindVertexArray(this.outdoorBatch.vao);
            gl.uniform1i(this.uniforms.uOutdoor, 1);
            if (!picking) {
                gl.enable(gl.BLEND);
                gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
                gl.depthMask(false);
            }
            gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, values.length / INSTANCE_STRIDE);
            gl.disable(gl.BLEND);
            gl.depthMask(true);
            gl.uniform1i(this.uniforms.uOutdoor, 0);
        };
        for (const {foam} of ordered) {
            if (foam) this.drawFoam(foam, picking, !picking && values.length ? drawLayers : null);
        }
        drawLayers();
    }
    drawFoam(parts, picking, drawBehind) {
        const gl = this.gl;
        this.foamBatches ??= [cube(),wedgeGeometry(),wedgeGeometry(true)].map(shape=>this.createBatch(shape));
        for (const [i,batch] of this.foamBatches.entries()) {
            gl.bindBuffer(gl.ARRAY_BUFFER,batch.instances);
            gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(parts[i]),gl.DYNAMIC_DRAW);
            batch.count = parts[i].length/INSTANCE_STRIDE;
        }
        const drawFaces = () => {
            for (const batch of this.foamBatches) {
                gl.bindVertexArray(batch.vao);
                gl.drawArraysInstanced(gl.TRIANGLES,0,batch.vertices,batch.count);
            }
        };
        // The source coats the whole convex-part assembly in a single layer.
        gl.uniform1i(this.uniforms.uBlendSolid,1);
        gl.enable(gl.CULL_FACE);
        if (drawBehind) {
            // Reuse the picking depth texture during the color pass. Each outdoor
            // fragment behind this coat draws once before the coat claims its depth.
            gl.bindFramebuffer(gl.FRAMEBUFFER, this.pickFramebuffer);
            gl.clear(gl.DEPTH_BUFFER_BIT);
            gl.colorMask(false,false,false,false);
            drawFaces();
            gl.colorMask(true,true,true,true);
            gl.bindFramebuffer(gl.FRAMEBUFFER, null);
            gl.activeTexture(gl.TEXTURE2);
            gl.bindTexture(gl.TEXTURE_2D, this.pickDepth);
            gl.uniform1i(this.uniforms.uBehindFoam, 1);
            gl.disable(gl.CULL_FACE);
            drawBehind();
            gl.enable(gl.CULL_FACE);
            gl.uniform1i(this.uniforms.uBehindFoam, 0);
            gl.bindTexture(gl.TEXTURE_2D, null);
            gl.activeTexture(gl.TEXTURE0);
        }
        if (!picking) {
            gl.colorMask(false,false,false,false);
            drawFaces();
            gl.colorMask(true,true,true,true);
            gl.depthFunc(gl.EQUAL);
            gl.enable(gl.BLEND);
            gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);
        }
        drawFaces();
        gl.depthFunc(gl.LEQUAL);
        gl.disable(gl.BLEND);
        gl.disable(gl.CULL_FACE);
        gl.uniform1i(this.uniforms.uBlendSolid,0);
    }
    pick(camera, x, y) {
        this.draw(camera, true);
        const pixel = new Uint8Array(4);
        const rect = this.canvas.getBoundingClientRect();
        const px = Math.min(this.width - 1, Math.max(0, Math.floor((x - rect.left) * this.width / rect.width)));
        const py = Math.min(this.height - 1, Math.max(0, this.height - 1 - Math.floor((y - rect.top) * this.height / rect.height)));
        this.gl.readPixels(px, py, 1, 1, this.gl.RGBA, this.gl.UNSIGNED_BYTE, pixel);
        this.gl.bindFramebuffer(this.gl.FRAMEBUFFER, null);
        return pixel[0] + pixel[1] * 256 + pixel[2] * 65536;
    }
    dispose() {
        this.terrain.dispose();
        const gl = this.gl;
        // CMU14 - sample depth inside curved planter backing triangles.
        // CMU14 prior: for (const batch of [...this.batches, this.outdoorBatch, this.latticeBodies,...(this.roundedShrubBatch ? [this.roundedShrubBatch] : []),...(this.foamBatches || [])]) {
        for (const batch of [...this.batches, ...this.plantBatches.values(), this.outdoorBatch, this.latticeBodies,...(this.roundedShrubBatch ? [this.roundedShrubBatch] : []),...(this.foamBatches || [])]) {
            gl.deleteBuffer(batch.geometry);
            gl.deleteBuffer(batch.instances);
            gl.deleteVertexArray(batch.vao);
        }
        gl.deleteFramebuffer(this.pickFramebuffer);
        gl.deleteTexture(this.pickColor);
        gl.deleteTexture(this.surfaceTexture);
        gl.deleteBuffer(this.stainClips);
        gl.deleteTexture(this.pickDepth);
        // CMU14 - sample depth inside curved planter backing triangles.
        if (this.plantProgram) gl.deleteProgram(this.plantProgram.program);
        gl.deleteProgram(this.program);
    }
}
