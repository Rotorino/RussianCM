// Ordinary region rendering samples the authored frames at their source delays.
// CMU14 - keep the original 32-pixel face on each stacked plant.
export function potParts(entity, parts) {
    const fit = ([x, y, z]) => [x, y * entity.potDepthScale, z];
    return parts.map(p => ({...p, min:fit(p.min), max:fit(p.max)}));
}
function sourceFrame(delays, seconds) {
    const period = delays.reduce((total, delay) => total + delay, 0);
    // Decimal RSI delays can sum just above a frame boundary (27.2 s on cobweb1).
    // Treat only floating-point accumulation error as the start of the next frame.
    const tolerance = Number.EPSILON * (Math.abs(seconds) + period) * delays.length;
    let phase = seconds % period;
    for (let i = 0; i < delays.length; i++) {
        if (phase + tolerance < delays[i]) return i;
        phase -= delays[i];
    }
    return 0;
}

export function outdoorParts(entity, model, seconds) {
    if (model.liquidCornerFrames) {
        const frame = sourceFrame(model.liquidFrameDelays, seconds);
        const slots = frame ? model.liquidCornerFrames[frame - 1] : model.cornerSurfaces;
        const states = entity.cornerStates || [0, 0, 0, 0];
        return model.parts.map((part, i) => i < 4 ? {...part, surface: slots[4 * states[i] + [0, 2, 1, 3][i]]} : part);
    }
    if (entity.outdoorPresentation === 'fountain stream') {
        const pose = model.spriteStates[model.referenceState];
        return pose.frames[sourceFrame(pose.delays, seconds)].parts.filter(p => p.label === 'Flowing water');
    }
    // CMU14 - match the source appearance and saved marker selection.
    // CMU14 prior: if (entity.outdoorPresentation === 'source atmosphere' || entity.outdoorPresentation === 'floating root lattice' ||
    // CMU14 - keep the six-frame flower on the source clock.
    if (entity.outdoorPresentation === 'potted flower' || entity.outdoorPresentation === 'source atmosphere' || entity.outdoorPresentation === 'floating root lattice' ||
        entity.outdoorPresentation === 'animated landing sign' || entity.outdoorPresentation === 'bonfire' ||
        entity.outdoorPresentation === 'animated alien bush' || entity.outdoorPresentation === 'planet water waves' || entity.outdoorPresentation === 'overhead cobweb' || entity.outdoorPresentation === 'emerald medal') {
        const pose = model.spriteStates[model.referenceState];
        const parts = pose.frames[sourceFrame(pose.delays, seconds)].parts;
        // CMU14 - apply the shared stack transform after sampling the flower.
        if (entity.potDepthScale) return potParts(entity, parts);
        if (entity.outdoorPresentation === 'planet water waves' && entity.spriteStateTint && entity.spriteStateTint !== '#FFFFFF')
            return parts.map(part => ({...part, color:entity.spriteStateTint}));
        return parts;
    }
    if (entity.outdoorPresentation === 'chasm surface') {
        const states = entity.cornerStates || [0, 0, 0, 0];
        return model.parts.map((part, i) => ({...part, surface: model.cornerSurfaces[4 * states[i] + [0, 2, 1, 3][i]]}));
    }
    return model.parts;
}
