// A serialized decal uses the same first source frame that DecalOverlay draws.
export function orderGridDecals(ordered) {
    const groups = new Map();
    ordered.forEach(({entity,position}, i) => {
        if (!entity.decalIndex) return;
        const key = JSON.stringify([entity.level,entity.decalGrid,position[2]]);
        if (!groups.has(key)) groups.set(key,[]);
        groups.get(key).push(i);
    });
    for (const slots of groups.values()) {
        if (slots.length < 2) continue;
        const sorted = slots.map(i => ordered[i]).sort(({entity:a},{entity:b}) =>
            a.decalZIndex-b.decalZIndex || a.decalIndex[0]-b.decalIndex[0] ||
            a.decalIndex[1]-b.decalIndex[1] || a.decalIndex[2]-b.decalIndex[2]);
        slots.forEach((slot,i) => ordered[slot]=sorted[i]);
    }
}

export function decalModels(definitions) {
    return Object.entries(definitions).map(([id, {size}]) => {
        const [x,y] = size.map(pixels => pixels/64);
        const top = id.startsWith('stain:') ? .012 : .006;
        return [id, {id, label:id.slice(6), status:'source decal', parts:[{label:'decal',
            min:[-x,-y,top-.001], max:[x,y,top], color:'#FFFFFF', surface:id, surfaceAxis:'XY'}]}];
    });
}

export async function withDecalFrames(atlas, definitions, surfaces, maxSize) {
    const entries = Object.entries(definitions);
    if (!entries.length) return atlas;
    const width = Math.max(atlas.width, ...entries.map(([,art]) => art.size[0]));
    let x = 0, y = atlas.height, row = 0;
    const placements = [];
    for (const [id, art] of entries) {
        const [w,h] = art.size;
        if (x+w > width) { y += row; x = 0; row = 0; }
        placements.push([id, art.textureUrl, x, y, w, h]);
        x += w;
        row = Math.max(row,h);
    }
    const canvas = document.createElement('canvas');
    canvas.width = width; canvas.height = y+row;
    if (canvas.width > maxSize || canvas.height > maxSize) throw new Error('Grid decal atlas exceeds the device limit.');
    const ctx = canvas.getContext('2d');
    ctx.drawImage(atlas,0,0);
    const images = new Map();
    await Promise.all(placements.map(async ([id,url,left,top,w,h]) => {
        if (!images.has(url)) {
            const image = new Image();
            image.src = url;
            images.set(url,image.decode().then(() => image));
        }
        const image = await images.get(url);
        ctx.drawImage(image,0,0,w,h,left,top,w,h);
        surfaces.set(id,{rect:[left,top,w,h]});
    }));
    return canvas;
}
