import {appendBox, INSTANCE_STRIDE} from './renderer.js';
// CMU14 - apply the same depth fit to static and animated plants.
import {potParts} from './outdoor-appearance.js';
import {entityLevel} from './levels.js';
import {FloatBuffer} from './float-buffer.js';

export function structural(entity) { return /wall|window|shutter|airlock|door|curtain|barricade|railing|fence/i.test(entity.prototype); }

export function entityParts(entity, model, variants, entities) {
    if (entity.sharedUtilityGrille != null && model) {
        const shared = entities.some(mount => mount.id === entity.sharedUtilityGrille &&
            entityLevel(mount) === entityLevel(entity) && mount._kind === 'exact' &&
            mount.utilityMountPose === 'empty');
        return shared ? [] : model.parts;
    }
    // CMU14 - match the source appearance and saved marker selection.
    // CMU14 prior: return variants?.[entity.geometryKey] || model?.parts;
    // CMU14 - share the physical depth intervals with the portable root scale.
    const parts = variants?.[entity.geometryKey] || model?.parts;
    return entity.potDepthScale && parts ? potParts(entity, parts) : parts;
}

export function buildEntityGeometry(entities, models, variants, surfaces, {center, radius, showKinds, cutaway, maxHeight, focusLevel}) {
    const values = new FloatBuffer(), rounded = new FloatBuffer(), wedges = new FloatBuffer(), reverseWedges = new FloatBuffer(), foliage = new FloatBuffer();
    const cylinders = Array.from({length: 3}, () => new FloatBuffer());
    const slanted = Array.from({length: 4}, () => new FloatBuffer());
    const slantedNames = ['SlantedX','SlantedXReverse','SlantedY','SlantedYReverse'];
    let exact = 0, inherited = 0, unmapped = 0;
    const outdoor = [];
    const inside = (x, y) => Math.abs(x - center[0]) <= radius && Math.abs(y - center[1]) <= radius;
    const remains = entities.filter(entity => ['CMU3DPlanetAsh','CMU3DPlanetRMCParasiteProp'].includes(entity.modelId));
    for (const entity of entities) {
        // CMU14 prior: if (!inside(entity.position[0], entity.position[1]) || !showKinds.has(entity._kind)) continue;
        if (!showKinds.has(entity._kind)) continue;
        const model = models.get(entity.modelId);
        if (!inside(entity.position[0], entity.position[1])) {
            if (!entity.decalCoordinates || !model?.parts?.length) continue;
            const [w,h] = model.parts[0].max;
            const c = Math.abs(Math.cos(entity.yaw)), s = Math.abs(Math.sin(entity.yaw));
            let dx = w*c+h*s, dy = w*s+h*c;
            if (entity.decalGridYaw != null) dx = dy = Math.max(dx,dy);
            if (Math.abs(entity.position[0]-center[0]) >= radius+dx-1e-8 ||
                Math.abs(entity.position[1]-center[1]) >= radius+dy-1e-8) continue;
        }
        const landingSign = model?.referenceRsi === '_RMC14/Structures/landing_signs.rsi';
        const bonfire = model?.id === 'CMU3DPlanetBonfire';
        const emeraldMedal = model?.referencePrototype === 'RMCMedalEmeraldService' &&
            model.referenceRsi === '_RMC14/Objects/Medals/emerald.rsi';
        const cobweb = model?.referenceRsi === 'Structures/Decoration/cobweb.rsi' &&
            entity.spriteState === model.referenceState && (entity.prototype === 'Cobweb1' || entity.prototype === 'Cobweb2');
        const alienBush = entity.prototype === 'RMCAlienBush1' && model?.referencePrototype === entity.prototype &&
            entity.spriteState === 'alienplant1' && model.referenceState === entity.spriteState;
        // Charon's four baked lava frames use the same synchronized surface pass.
        const wave = ['CMUCharonsCrucibleCatwalkAlt', 'CMUCharonsCrucibleCatwalkGlassLattice',
            'CMUCharonsCrucibleCatwalkGlassLatticeAlt', 'CMUHunterShipOverlayGroundMapSeashallowSouth','CMUOverlayWater','CMUEntityShepDesertWaterDeep','RMCRiverSorokyne','RMCFloorShallowWaterEntityRed','RMCFloorShallowWaterEntityDarkRed','AUEntityShepBeachEdge','AUEntityShepBeachCorner','AUEntityShepBeachCornerEdge','RMCEntityDesertWaterShallowEdge','RMCEntityDesertWaterShallowCorner','RMCEntityDesertWaterShallowCornerEdge','RMCEntityDesertWaterShallow', 'RMCEntityDesertWaterDeep', 'CMFloorShallowWaterEntity', 'CMFloorDeepWaterEntity'].includes(entity.prototype) &&
            model?.referencePrototype === entity.prototype && entity.spriteState === model.referenceState;
        // CMU14 - match the source appearance and saved marker selection.
        // CMU14 prior: if ((landingSign || bonfire || emeraldMedal || cobweb || wave || alienBush) && model.spriteStates?.[model.referenceState]?.frames.length > 1) {
        // CMU14 prior: const presentation = alienBush ? 'animated alien bush' : wave ? 'planet water waves' : cobweb ? 'overhead cobweb' : landingSign ? 'animated landing sign' : bonfire ? 'bonfire' : 'emerald medal';
        // CMU14 - honor the original flower clock for saved and spawned pots.
        const bloom = model?.id === 'CMU3DUpstreamPottedPlant26' && entity.prototype === 'PottedPlant26' &&
            entity.spriteState === 'plant-26' && model.referenceState === entity.spriteState;
        if ((bloom || landingSign || bonfire || emeraldMedal || cobweb || wave || alienBush) && model.spriteStates?.[model.referenceState]?.frames.length > 1) {
            const presentation = bloom ? 'potted flower' : alienBush ? 'animated alien bush' : wave ? 'planet water waves' : cobweb ? 'overhead cobweb' : landingSign ? 'animated landing sign' : bonfire ? 'bonfire' : 'emerald medal';
            outdoor.push({entity:{...entity,outdoorPresentation:presentation},model});
            exact++;
            continue;
        }
        // Older saved scenes and individual model previews may lack the presentation field.
        const groundDecal = model?.referencePrototype?.startsWith('CMUHunterShip') &&
            model.referencePrototype.includes('ObjEffectDecal') && model.id === 'CMU3DPlanet'+model.referencePrototype;
        const iceShard = model?.referencePrototype === 'RMCShardIce' && model.randomSpritePrototypes?.includes('RMCShardIce');
        if (model && (entity.outdoorPresentation || model.liquidCornerFrames || groundDecal || iceShard)) {
            const directions = ['source atmosphere','saved garden flamingo'].includes(entity.outdoorPresentation)
                ? model.directionalModels?.map(id => models.get(id)) : null;
            let stain = variants?.[entity.geometryKey];
            if (!stain?.some(part => part.stainUV || part.treadUV)) stain = null;
            if (stain && cutaway && entityLevel(entity) === focusLevel)
                stain = stain.filter(part => part.min[2] < maxHeight + .011);
            outdoor.push({entity, model: stain ? {...model, parts:stain} : model, directions, blendSolid:iceShard,
                stainComposite: models.get(entity.stainComposite)});
            exact++;
            continue;
        }
        const parts = entityParts(entity, model, variants, entities);
        if (entity.sharedUtilityGrille != null && parts?.length === 0) {
            exact++;
            continue;
        }
        if (parts?.length) {
            if (entity.glowCoverParts) {
                const covers = entity.glowCoverParts.map(i=>parts[i]).filter(part=>part &&
                    (!cutaway || entityLevel(entity)!==focusLevel || part.max[2]<=maxHeight));
                if (covers.length) outdoor.push({entity:{...entity,outdoorPresentation:'Hunter deck transparency'},
                    model:{parts:covers}});
            }
            const position = entity.position.map((value, axis) => value + (entity.renderOffset?.[axis] || 0));
            const options = cutaway && entityLevel(entity) === focusLevel && (structural(entity) || model?.wallMounted) ? {maxHeight} : {};
            if (entity.prototype === 'RMCFoamedAluminiumMetal' && entity.foamPose && remains.some(other =>
                entityLevel(other) === entityLevel(entity) && Math.hypot(
                    position[0]-other.position[0]-(other.renderOffset?.[0] || 0),
                    position[1]-other.position[1]-(other.renderOffset?.[1] || 0)) <= Math.hypot(.5,.5)+Math.hypot(1.5,.5))) {
                const foam = [[],[],[]];
                for (const part of parts) {
                    const index = part.shape === 'WedgeYReverse' ? 2 : part.shape === 'WedgeY' ? 1 : 0;
                    appendBox(foam[index],part.min,part.max,part.color,position,entity.renderYaw ?? entity.yaw ?? 0,
                        entity._pickId,{...options,partYaw:part.yaw,partPitch:part.pitch,surface:surfaces.get(part.surface),
                            surfaceAxis:part.surfaceAxis,surfaceFlipU:part.surfaceFlipU,unshaded:part.unshaded});
                }
                outdoor.push({entity,model,foam});
                exact++;
                continue;
            }
            for (const part of parts) {
                if (landingSign && part.label === 'Translucent source details') {
                    outdoor.push({entity:{...entity,outdoorPresentation:'landing sign details'},model:{parts:[part]}});
                    continue;
                }
                if (model?.id?.startsWith('CMU3DPlanetFountain')) {
                    if (part.label === 'Flowing water') {
                        outdoor.push({entity:{...entity,outdoorPresentation:'fountain stream'},model});
                        continue;
                    }
                    if (part.label === 'Fountain shadow') {
                        outdoor.push({entity:{...entity,outdoorPresentation:'fountain shadow'},model:{parts:[part]}});
                        continue;
                    }
                }
                if (part.singleSided && part.surface === 'CMU3DPlanetHybrisaMeshShadow') {
                    outdoor.push({entity:{...entity,outdoorPresentation:'mesh shadow'},model:{parts:[part]}});
                    continue;
                }
                if (part.singleSided && part.surface?.startsWith('CMU3DPlanetCharonPlatformSurface')) {
                    outdoor.push({entity:{...entity,outdoorPresentation:'lava border shadow'},model:{parts:[part]}});
                    continue;
                }
                if (part.singleSided && part.surface?.startsWith('CMU3DPlanetAshroseSurface')) {
                    outdoor.push({entity:{...entity,outdoorPresentation:'ashrose edge'}, model:{parts:[part]}});
                    continue;
                }
                if ((part.label === 'Ground shadow' || part.label === 'Contact shadow') && part.singleSided &&
                    (part.surface?.startsWith('CMU3DPlanetBanerjeeCactiSurface') ||
                     part.surface?.startsWith('CMU3DPlanetCharonGrassSurface') ||
                     part.surface?.startsWith('CMU3DPlanetCharonFungiSurface') ||
                     part.surface?.startsWith('CMU3DPlanetCharonLightSurface'))) {
                    outdoor.push({entity:{...entity, outdoorPresentation:'grass shadow'}, model:{parts:[part]}});
                    continue;
                }
                if (model?.id === 'CMU3DPlanetTorii' && part.label === 'ground decal') {
                    outdoor.push({entity:{...entity, outdoorPresentation:'grass shadow'}, model:{parts:[part]}});
                    continue;
                }
                if (part.label==='Original cast shadow' && model?.id.startsWith('CMU3DPlanetColossalWarrior')) {
                    outdoor.push({entity:{...entity,outdoorPresentation:'statue shadow'},model:{parts:[part]}});
                    continue;
                }
                // CMU14 - retain the source alpha before the ordered coverage pass.
                const sourceAlpha = model.id === 'CMU3DPlanetRMCPlanterBox' ||
                    /^CMU3DPlanet(?:Groundcover|Minerals|Planters|Shrubs|Specimens|Trees|Vases)Surface[0-9]+$/.test(part.surface) ||
                    model.id === 'CMU3DPlanetSpiderWeb' ||
                    (part.surface?.startsWith('CMU3DPlanetOutdoorSurface') && part.label === 'flora decal') ||
                    (part.surface?.startsWith('CMU3DPlatformEdgeArt') && /^(fascia|edge) /.test(part.label)) ||
                    (part.surface === 'CMU3DReduxSurface3936' && part.label === 'source upper face');
                // CMU14 prior: appendBox(part.shape === 'Foliage' ? foliage : slantedNames.includes(part.shape) ? slanted[slantedNames.indexOf(part.shape)] : part.shape === 'WedgeYReverse' ? reverseWedges : part.shape === 'WedgeY' ? wedges : part.shape?.startsWith('Cylinder') ? cylinders['XYZ'.indexOf(part.shape.at(-1))] : part.shape === 'Ellipsoid' ? rounded : values, part.min, part.max, part.color || '#A0ACAA', position, entity.renderYaw ?? entity.yaw ?? 0, entity._pickId, {...options, partYaw: part.yaw, partPitch: part.pitch, unshaded: part.unshaded, sourceAlpha: model.id === 'CMU3DPlanetRMCPlanterBox' || /^CMU3DPlanet(?:Groundcover|Minerals|Planters|Shrubs|Specimens|Trees|Vases)Surface[0-9]+$/.test(part.surface), surface: entity.mineralSurfaces?.get((entity.cornerStates || entity.glowshroomReceiver?.byPart) ? part.label : part.surface || part.label) || surfaces.get(part.surface), surfaceAxis: part.surfaceAxis, surfaceFlipU: part.surfaceFlipU});
                // CMU14 - sample depth inside curved planter backing triangles.
                // CMU14 prior: appendBox(part.shape === 'Foliage' ? foliage : slantedNames.includes(part.shape) ? slanted[slantedNames.indexOf(part.shape)] : part.shape === 'WedgeYReverse' ? reverseWedges : part.shape === 'WedgeY' ? wedges : part.shape?.startsWith('Cylinder') ? cylinders['XYZ'.indexOf(part.shape.at(-1))] : part.shape === 'Ellipsoid' ? rounded : values, part.min, part.max, part.color || '#A0ACAA', position, entity.renderYaw ?? entity.yaw ?? 0, entity._pickId, {...options, partYaw: part.yaw, partPitch: part.pitch, unshaded: part.unshaded, sourceAlpha, surface: entity.mineralSurfaces?.get((entity.cornerStates || entity.glowshroomReceiver?.byPart) ? part.label : part.surface || part.label) || surfaces.get(part.surface), surfaceAxis: part.surfaceAxis, surfaceFlipU: part.surfaceFlipU});
                const plantBacking = !part.surface && (part.shape === 'Ellipsoid' || part.shape === 'CylinderZ') &&
                    // CMU14 - include opaque backing under botanical skins, including random tree poses.
                    // CMU14 prior: /^CMU3DPlanet(?:CM)?PottedPlant[0-9]+$/.test(model.id) && / reverse [0-9]+$/.test(part.label);
                    model.id.startsWith('CMU3DPlanet') &&
                    /^(crown cluster|woody branch|leaf cluster|vessel) reverse [0-9]+$/.test(part.label);
                // CMU14 prior: appendBox(part.shape === 'Foliage' ? foliage : slantedNames.includes(part.shape) ? slanted[slantedNames.indexOf(part.shape)] : part.shape === 'WedgeYReverse' ? reverseWedges : part.shape === 'WedgeY' ? wedges : part.shape?.startsWith('Cylinder') ? cylinders['XYZ'.indexOf(part.shape.at(-1))] : part.shape === 'Ellipsoid' ? rounded : values, part.min, part.max, part.color || '#A0ACAA', position, entity.renderYaw ?? entity.yaw ?? 0, entity._pickId, {...options, plantBacking, partYaw: part.yaw, partPitch: part.pitch, unshaded: part.unshaded, sourceAlpha, surface: entity.mineralSurfaces?.get((entity.cornerStates || entity.glowshroomReceiver?.byPart) ? part.label : part.surface || part.label) || surfaces.get(part.surface), surfaceAxis: part.surfaceAxis, surfaceFlipU: part.surfaceFlipU});
                // CMU14 - lookup by authored index when labels and surfaces repeat.
                // CMU14 - preserve the exposed rock pixels around the intake.
                let faceSurface = entity.mineralSurfaces?.get(entity.glowshroomReceiver?.byIndex ? parts.indexOf(part) : (entity.cornerStates || entity.glowshroomReceiver?.byPart) ? part.label : part.surface || part.label) || surfaces.get(part.surface);
                if (faceSurface && part.terrainRect) {
                    const [x,y,x1,y1] = part.terrainRect;
                    const [left,top] = faceSurface.rect;
                    faceSurface = {...faceSurface, rect:[left+x,top+y,x1-x,y1-y]};
                }
                appendBox(part.shape === 'Foliage' ? foliage : slantedNames.includes(part.shape) ? slanted[slantedNames.indexOf(part.shape)] : part.shape === 'WedgeYReverse' ? reverseWedges : part.shape === 'WedgeY' ? wedges : part.shape?.startsWith('Cylinder') ? cylinders['XYZ'.indexOf(part.shape.at(-1))] : part.shape === 'Ellipsoid' ? rounded : values, part.min, part.max, part.color || '#A0ACAA', position, entity.renderYaw ?? entity.yaw ?? 0, entity._pickId, {...options, plantBacking, partYaw: part.yaw, partPitch: part.pitch, unshaded: part.unshaded, sourceAlpha, surface: faceSurface, surfaceAxis: part.surfaceAxis, surfaceFlipU: part.surfaceFlipU});
            }
            if (entity._kind === 'exact') exact++; else inherited++;
        } else {
            const wall = structural(entity);
            const halfWidth = entity.unsupportedState ? 0.10 : wall ? 0.47 : 0.18;
            const height = entity.unsupportedState ? 0.15 : wall ? 0.52 : 0.23;
            appendBox(values, [-halfWidth, -halfWidth, 0.005], [halfWidth, halfWidth, height], entity.unsupportedState ? '#DDAD60' : '#7A9296',
                entity.position.map((v,i)=>v+(entity.renderOffset?.[i]||0)), entity.yaw || 0, entity._pickId, {alpha: 0.48});
            unmapped++;
        }
    }
    return {
        values: values.finish(), rounded: rounded.finish(), cylinders: cylinders.map(data => data.finish()),
        wedges: wedges.finish(), reverseWedges: reverseWedges.finish(), slanted: slanted.map(data => data.finish()), foliage: foliage.finish(),
        exact, inherited, unmapped, outdoor,
        solidCount: [values, rounded, ...cylinders, wedges, reverseWedges, ...slanted, foliage].reduce((sum, data) => sum + data.length, 0) / INSTANCE_STRIDE,
    };
}
