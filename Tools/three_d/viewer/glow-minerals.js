// Place each lit mineral strip beside its incident-light samples in the viewer atlas.
// CMU14 prior: export function withMineralLight(atlas, entities, models, surfaces, maxSize) {
export function withMineralLight(atlas, entities, models, surfaces, maxSize, variants = {}) {
    const strips = [];
    // CMU14 - repeated wave frames with identical incident samples can share one atlas strip set.
    const waveStrips = new Map();
    // CMU14 - a small source atlas may be narrower than one lit strip.
    let atlasWidth = atlas.width;
    let x = 0, y = atlas.height, row = 0;
    for (const entity of entities) {
        // CMU14 - include incident plant light on saved grid decals.
        // CMU14 prior: const light = entity.glowshroomReceiver;
        const light = entity.decalLight ?? entity.glowshroomReceiver;
        if (!light?.sourceRects) continue;
        // CMU14 - include incident plant light on saved grid decals.
        // CMU14 prior: const model = models.get(entity.modelId);
        const model = entity.decalLight
            ? {parts:[{label:'decal', surface:entity.modelId}]} : models.get(entity.modelId);
        if (!model) continue;
        // CMU14 - include the directional model and exact field scale in the key.
        const waveKey = light.waterWaves && JSON.stringify([entity.modelId, entity.spriteState, light.peak, light.samples]);
        if (waveKey && waveStrips.has(waveKey)) {
            entity.mineralSurfaces = waveStrips.get(waveKey);
            continue;
        }
        const bytes = atob(light.samples);
        entity.mineralSurfaces = new Map();
        // CMU14 - this map is only filled during atlas construction.
        if (waveKey) waveStrips.set(waveKey, entity.mineralSurfaces);
        let canopyField;
        // CMU14 prior: let parts = model.parts;
        // CMU14 prior: let parts = light.vine ? (variants[entity.geometryKey] ?? model.parts) : model.parts;
        let parts = (light.vine || light.groundPlants) ? (variants[entity.geometryKey] ?? model.parts) : model.parts;
        if (light.animatedStrips) {
            const frames = model.spriteStates?.[entity.spriteState]?.frames;
            // Cobweb frames reuse exactly positioned source strips.
            // CMU14 prior: if (frames) parts = [...new Map(frames.flatMap(frame =>
            // CMU14 prior: frame.parts.map(part => [part.surface, part]))).values()];
            // CMU14 - each animated bush texture retains the original band index.
            if (frames) parts = [...new Map(frames.flatMap(frame =>
                frame.parts.map((part, band) => light.byIndex
                    ? [part.surface || part.label, {...part, band}]
                    : [part.surface, part]))).values()];
        }
        if (light.wallEdges?.["south canopy"] || light.wallEdges?.["north canopy"]) {
            const canopy = parts[4];
            parts = [...parts.slice(0,4), {...canopy,label:"south canopy"},
                {...canopy,label:"north canopy"}, ...parts.slice(5)];
        }
        for (const [index, part] of parts.entries()) {
            // CMU14 prior: let crop = light.sourceRects[part.label];
            // CMU14 - repeated pitcher bands cannot be keyed by label or paint.
            // CMU14 prior: let crop = light.sourceRects[light.byIndex ? index : part.label];
            let crop = light.sourceRects[light.byIndex ? (part.band ?? index) : part.label];
            const corner = entity.cornerStates?.[index];
            const surface = corner != null && model.cornerSurfaces
                ? model.cornerSurfaces[4*corner + [0,2,1,3][index]] : part.surface;
            // CMU14 prior: const source = surfaces.get(surface);
            // CMU14 - white texels preserve the original vertex tint on solid stems.
            const source = light.byIndex && !surface ? {solid:true} : surfaces.get(surface);
            const projection = light.projection;
            // CMU14 prior: const relief = light.canopyRelief && part.label?.includes(" foliage relief ");
            // CMU14 prior: const relief = light.canopyRelief && part.label?.includes(" foliage relief ") || (light.vine && !surface);
            const relief = light.canopyRelief && part.label?.includes(" foliage relief ") || ((light.vine || light.groundPlants) && !surface);
            const reliefStrip = atlasRect => ({
                // CMU14 prior: mineralLight:3,
                // CMU14 prior: mineralLight:light.vine ? 6 : light.radialRGB ? 5 : 3,
                mineralLight:(light.vine || light.groundPlants) ? 6 : light.radialRGB ? 5 : 3,
                // One 32px field per canopy. The other two components hold this relief's center in texels.
                rect:[atlasRect[0], atlasRect[1], 16+16*(part.min[0]+part.max[0]), 16-16*(part.min[1]+part.max[1])]
            });
            if (relief && canopyField) {
                entity.mineralSurfaces.set(part.label, reliefStrip(canopyField));
                continue;
            }
            const cap = relief || (!source && projection && (projection.shrub || part.label?.includes(" cap facet ")));
            const edge = light.wallEdges?.[part.label];
            let capBounds;
            if (relief) {
                crop = capBounds = [0, 0, 32, 32];
            } else if (edge && source) {
                crop = [0, 0, source.rect[2], source.rect[3]];
            } else if (cap) {
                capBounds = [projection.center + 32*part.min[0], projection.bottom - 32*part.max[2]/projection.rise,
                             projection.center + 32*part.max[0], projection.bottom - 32*part.min[2]/projection.rise];
                crop = [Math.floor(capBounds[0] + 1e-9), Math.floor(capBounds[1] + 1e-9),
                        Math.ceil(capBounds[2] - 1e-9), Math.ceil(capBounds[3] - 1e-9)];
            } else if (!crop || !source) continue;
            const [left, top, right, bottom] = crop;
            const w = right-left, h = bottom-top;
            const channels = light.radialRGB ? 3 : 1;
            const field = new ImageData(w*channels, h);
            let lit = false;
            for (let v = 0; v < h; v++) for (let u = 0; u < w; u++) for (let channel=0;channel<channels;channel++) {
                const i = 2*channel + 2*channels*(edge?.length === 32 ? edge[u] : edge ? edge[0]+u*edge[1] : (top+v)*(light.width ?? 32)+left+u);
                const sample = bytes.charCodeAt(i) + 256*bytes.charCodeAt(i+1);
                const offset = 4*((v*channels+channel)*w+u);
                field.data[offset+3] = 255;
                if (!sample) continue;
                lit = true;
                const dose = sample*light.peak/65535;
                const exponent = Math.ceil(Math.log2(dose));
                const mantissa = Math.round(dose * 65535 / (2**exponent));
                field.data[offset] = mantissa & 255;
                field.data[offset+1] = mantissa >> 8;
                field.data[offset+2] = exponent+128;
            }
            if (!lit) continue;
            // CMU14 prior: const width = cap ? w : (1+channels)*w;
            const width = cap ? channels*w : (1+channels)*w;
            // CMU14 prior: if (x+width > atlas.width) { x = 0; y += row; row = 0; }
            atlasWidth = Math.max(atlasWidth, width);
            if (x+width > atlasWidth) { x = 0; y += row; row = 0; }
            // CMU14 prior: if (width > atlas.width || y+h > maxSize) throw new Error('Mineral light exceeds the viewer atlas size.');
            if (atlasWidth > maxSize || y+h > maxSize) throw new Error('Mineral light exceeds the viewer atlas size.');
            const rect = cap ? [x+capBounds[0]-left, y+capBounds[1]-top,
                                capBounds[2]-capBounds[0], capBounds[3]-capBounds[1]] : [x,y,w,h];
            const strip = {rect, mineralLight:light.radialRGB ? 4 : relief ? 3 : cap ? 2 : 1};
            if (relief) canopyField = rect;
            // CMU14 prior: entity.mineralSurfaces.set((entity.cornerStates || light.byPart) ? part.label : surface || part.label, relief ? reliefStrip(rect) : strip);
            // CMU14 - keep each layer's light local to this instance.
            // CMU14 prior: const key = light.byIndex ? index : (entity.cornerStates || light.byPart) ? part.label : surface || part.label;
            const key = light.byIndex && !light.animatedStrips ? index :
                (entity.cornerStates || light.byPart) ? part.label : surface || part.label;
            entity.mineralSurfaces.set(key, relief ? reliefStrip(rect) : strip);
            // CMU14 - include incident plant light on saved grid decals.
            // CMU14 prior: strips.push({source, field, x, y, w, h});
            strips.push({source, field, x, y, w, h, decal:!!entity.decalLight});
            x += width;
            row = Math.max(row,h);
        }
    }
    if (!strips.length) return {atlas, strips};
    const canvas = document.createElement('canvas');
    // CMU14 prior: canvas.width = atlas.width;
    canvas.width = atlasWidth;
    canvas.height = y+row;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(atlas,0,0);
    // CMU14 - include incident plant light on saved grid decals.
    // CMU14 prior: for (const {source,field,x,y,w,h} of strips) {
    for (const {source,field,x,y,w,h,decal} of strips) {
        // Decal frames live on the combined canvas, outside the original model PNG.
        if (decal) ctx.drawImage(atlas, ...source.rect, x, y, w, h);
        // CMU14 - constant paint comes from the part tint.
        if (source?.solid) {
            ctx.fillStyle = '#fff';
            ctx.fillRect(x, y, w, h);
        }
        ctx.putImageData(field,source ? x+w : x,y);
    }
    return {atlas: canvas, strips};
}

// Reuse straight-alpha RGB from the PNG. A canvas round trip quantizes leaf edges.
export function uploadSourceStrips(gl, image, strips) {
    if (!strips.length) return;
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, image);
    try {
        // CMU14 - include incident plant light on saved grid decals.
        // CMU14 prior: for (const {source, x, y, w, h} of strips) {
        // CMU14 prior: if (!source) continue;
        for (const {source, x, y, w, h, decal} of strips) {
            // CMU14 prior: if (!source || decal) continue;
            if (!source || decal || source.solid) continue;
            gl.pixelStorei(gl.UNPACK_SKIP_PIXELS, source.rect[0]);
            gl.pixelStorei(gl.UNPACK_SKIP_ROWS, source.rect[1]);
            gl.texSubImage2D(gl.TEXTURE_2D, 0, x, y, w, h, gl.RGBA, gl.UNSIGNED_BYTE, image);
        }
    } finally {
        gl.pixelStorei(gl.UNPACK_SKIP_PIXELS, 0);
        gl.pixelStorei(gl.UNPACK_SKIP_ROWS, 0);
    }
}
