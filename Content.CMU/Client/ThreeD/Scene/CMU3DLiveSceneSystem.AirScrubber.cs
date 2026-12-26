using System.Numerics;
using Content.Client.Atmos.EntitySystems;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.SubFloor;
using Content.Shared.Toggleable;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryAirScrubber(CMU3DSceneCatalog catalog, EntityUid uid, SpriteComponent sprite,
        CMU3DModelPrototype model, float yaw, out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        var passive=model.ReferencePrototype=="GasPassiveVent";
        var outlet=model.ReferencePrototype=="CMUOutletInjector";
        var trinary = model.ReferencePrototype is "GasFilter" or "GasMixer" or "CMUGasMixerFlipped";
        var unary=trinary || outlet || passive || model.ReferencePrototype=="GasVentPump";
        parts=[];
        key=string.Empty;
        if (!sprite.Visible || sprite.EnableDirectionOverride || sprite.Offset!=Vector2.Zero ||
            sprite.Scale!=Vector2.One || sprite.Rotation!=Angle.Zero ||
            !CMU3DSpriteAppearance.SupportsRotation(model,sprite.NoRotation,sprite.SnapCardinals,
                sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count!=0) ||
            !_sprites.LayerMapTryGet((uid,sprite),SubfloorLayers.FirstLayer,out var housing,false) ||
            (!passive && !outlet && (!_sprites.LayerMapTryGet((uid,sprite),"enabled",out var enabled,false) || enabled!=housing)) ||
            !_sprites.LayerMapTryGet((uid,sprite),PipeVisualLayers.Pipe,out var pipeIndex,false) || pipeIndex>=housing ||
            !_sprites.TryGetLayer((uid,sprite),housing,out var intake,false) || !intake.Visible ||
            !_sprites.TryGetLayer((uid,sprite),pipeIndex,out var pipe,false))
            return false;
        SpriteComponent.Layer? lamp = null;
        if (outlet)
        {
            if (!_sprites.LayerMapTryGet((uid,sprite), LightLayers.Unshaded, out var lampIndex, false) ||
                lampIndex <= housing || !_sprites.TryGetLayer((uid,sprite), lampIndex, out lamp, false) ||
                !lamp.Visible || lamp.DirOffset != SpriteComponent.DirectionOffset.None || lamp.CopyToShaderParameters != null ||
                lamp.ActualState is not { RsiDirections:RsiDirectionType.Dir4, DelayCount:1 })
                return false;
            var signal = Snapshot(lamp);
            // The stock indicator has an unshaded shader, which the generic snapshot rejects.
            if (lamp.ShaderPrototype != "unshaded" || lamp.Texture != null || lamp.Scale != Vector2.One ||
                lamp.Rotation != Angle.Zero || lamp.Offset != Vector2.Zero ||
                signal.State != "injector-unshaded" || signal.Frame != 0 ||
                !CMU3DSourceReference.Matches(signal.Rsi, model.ReferenceRsi))
                return false;
            var state = signal.Color == Color.FromHex("#5eff5e") ? "injector" :
                signal.Color == Color.FromHex("#990000") ? "injector-off" : null;
            if (state == null || !model.SpriteStates.TryGetValue(state, out var pose))
                return false;
            parts = pose.Frames[0].Parts;
            key = state + ":0";
        }
        foreach (var layer in sprite.AllLayers)
        {
            if (layer!=lamp && layer!=pipe && layer!=intake && layer.Visible && (layer.RsiState.IsValid || layer.Texture!=null))
                return false;
        }
        var basis=Snapshot(intake);
        if (!basis.IdentityTransform || basis.Color!=Color.White || intake.DirOffset!=SpriteComponent.DirectionOffset.None ||
            intake.CopyToShaderParameters!=null || !CMU3DSourceReference.Matches(basis.Rsi,model.ReferenceRsi))
            return false;
        var direction=SourceCardinal(yaw);
        var turn=direction switch { RsiDirection.North=>2, RsiDirection.West=>3, RsiDirection.East=>1, _=>0 };
        var pump=unary || model.ReferencePrototype=="CMVentPump";
        if (outlet)
        {
            if (basis.State != "injector" || basis.Frame != 0 ||
                intake.ActualState is not { RsiDirections:RsiDirectionType.Dir4, DelayCount:1 })
                return false;
        }
        else if (basis.State=="welded" && !pump)
        {
            if (intake.ActualState is not { RsiDirections:RsiDirectionType.Dir4, DelayCount:1 } ||
                basis.Frame!=0 || catalog.ScrubberLayer("Welded") is not {} welded)
                return false;
            parts=ScrubberTurn(welded.Parts,turn,Color.White);
            key=$"welded:{turn}";
        }
        else if (intake.ActualState is not {} anim || anim.RsiDirections!=(pump ? RsiDirectionType.Dir4 : RsiDirectionType.Dir1) ||
            !CMU3DSpriteAppearance.TryParts(model,basis,Vector2.Zero,Vector2.One,0,pump ? 4 : 1,anim.DelayCount,false,out parts,out key))
            return false;
        if (trinary && basis.State != model.ReferenceState)
        {
            // The source animation exceeds one model's part limit. Both halves follow the same live layer.
            if (catalog.TrinaryDetail(model) is not {} detail ||
                !CMU3DSpriteAppearance.TryParts(detail, basis, Vector2.Zero, Vector2.One, 0, 4,
                    4, false, out var inlay, out _))
                return false;
            parts = [..parts, ..inlay];
        }
        if (!pipe.Visible)
            return true;
        var connector=Snapshot(pipe);
        if (!connector.IdentityTransform || connector.Frame!=0 || connector.State!=(trinary ? "pipeTrinaryConnectors" : unary ? "pipeUnaryConnectors" : "pipeFourway") || connector.Color.A!=1 ||
            pipe.ActualState is not { RsiDirections:RsiDirectionType.Dir4, DelayCount:1 } ||
            pipe.DirOffset!=SpriteComponent.DirectionOffset.None || pipe.CopyToShaderParameters!=null)
            return false;
        var layerNumber=CMU3DSourceReference.Matches(connector.Rsi,"Structures/Piping/Atmospherics/pipe.rsi") ? 0 :
            CMU3DSourceReference.Matches(connector.Rsi,"Structures/Piping/Atmospherics/pipe_alt1.rsi") ? 1 :
            CMU3DSourceReference.Matches(connector.Rsi,"Structures/Piping/Atmospherics/pipe_alt2.rsi") ? 2 : -1;
        if (unary)
        {
            if (layerNumber!=0 || model.ReferenceDirection is not {} index ||
                catalog.ScrubberLayer((trinary ? "TrinaryDir" : outlet ? "OutletDir" : "UnaryDir") + index) is not {} stub)
                return false;
            parts=[..parts,..ScrubberTurn(stub.Parts,0,connector.Color,trinary)];
            key+=$":{stub.ID}:{connector.Color}";
            return true;
        }
        var variant=layerNumber==1 && (turn==2 || turn==3) ? 1 : 0;
        if (layerNumber<0 || catalog.ScrubberLayer($"Pipe{layerNumber}Dir{variant}") is not {} support)
            return false;
        parts=[..parts,..ScrubberTurn(support.Parts,pump ? 0 : turn,connector.Color)];
        key+=$":{support.ID}:{turn}:{connector.Color}";
        return true;
    }

    // The pipe is below FloorObjects. Loose objects and fan castings are above it.
    private void FitUnaryVents(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var vent in _unaryVents)
        {
            if (!vent.Primary)
                continue;
            var item = vent.Shape;
            offsets.TryGetValue(item.Uid, out var shift);
            foreach (var wire in _unaryVents)
            {
                if (wire.Parent != vent.Parent || wire.Shape.Position != item.Position ||
                    wire.ModelId != "CMU3DReduxCableApcExtension")
                    continue;
                offsets.TryGetValue(wire.Shape.Uid, out var cable);
                foreach (var box in item.Parts)
                {
                    if (box.Min.Z != 0)
                        continue;
                    foreach (var part in wire.Shape.Parts)
                    {
                        if (VerticalRangeOverBox(wire.Shape, part, item, box, excludeTouch: true) is { } span)
                            shift.Z = Math.Max(shift.Z, cable.Z + span.Y + .002f);
                    }
                }
                offsets[item.Uid] = shift;
            }
            if (vent.ModelId?.StartsWith("CMU3DMapTrinary", StringComparison.Ordinal) == true)
            {
                foreach (var crossing in _unaryVents)
                {
                    if (crossing.Parent != vent.Parent || crossing.Shape.Position != item.Position ||
                        crossing.ModelId?.StartsWith("CMU3DMapGasPipeStraightAlt1", StringComparison.Ordinal) != true)
                        continue;
                    var tube = crossing.Shape;
                    var above = FlowerSortOrder(tube.Uid, crossing.Sprite).CompareTo(FlowerSortOrder(item.Uid, vent.Sprite)) > 0;
                    offsets.TryGetValue(tube.Uid, out var pipeShift);
                    foreach (var box in item.Parts)
                    foreach (var part in tube.Parts)
                    {
                        if (VerticalRangeOverBox(tube, part, item, box, excludeTouch: true) is not {} span)
                            continue;
                        if (above)
                            pipeShift.Z = Math.Max(pipeShift.Z, shift.Z + box.Max.Z - span.X + .002f);
                        else
                            shift.Z = Math.Max(shift.Z, pipeShift.Z + span.Y - box.Min.Z + .002f);
                    }
                    offsets[tube.Uid] = pipeShift;
                    offsets[item.Uid] = shift;
                }
            }
            foreach (var upper in _unaryVents)
            {
                if (upper.Parent != vent.Parent || upper.Shape.Position != item.Position ||
                    upper.ModelId is not ("CMU3DMapAtmosDeviceFanDirectional" or "CMU3DReduxIgniter"))
                    continue;
                offsets.TryGetValue(upper.Shape.Uid, out var offset);
                foreach (var box in item.Parts)
                foreach (var part in upper.Shape.Parts)
                {
                    if (VerticalRangeOverBox(upper.Shape, part, item, box, excludeTouch: true) is { } span)
                        offset.Z = Math.Max(offset.Z, shift.Z + box.Max.Z - span.X + .002f);
                }
                offsets[upper.Shape.Uid] = offset;
            }
        }
    }

    private static IReadOnlyList<CMU3DModelPart> ScrubberTurn(IReadOnlyList<CMU3DModelPart> parts,int turn,Color tint,bool linear=false)
    {
        if (turn==0 && tint==Color.White)
            return parts;
        var result=new List<CMU3DModelPart>(parts.Count);
        foreach (var part in parts)
        {
            var center=(part.Min+part.Max)/2;
            var offset=turn switch {
                1=>new Vector2(center.Y,-center.X), 2=>new Vector2(-center.X,-center.Y),
                3=>new Vector2(-center.Y,center.X), _=>new Vector2(center.X,center.Y)
            };
            var shift=new Vector3(offset.X-center.X,offset.Y-center.Y,0);
            result.Add(new CMU3DModelPart { Label=part.Label, Min=part.Min+shift, Max=part.Max+shift, Yaw=-90*turn,
                Color=linear ? Color.ToSrgb(Color.FromSrgb(part.Color) * Color.FromSrgb(tint)) : part.Color*tint, Surface=part.Surface, SurfaceAxis=part.SurfaceAxis });
        }
        return result;
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DModelPrototype? TrinaryDetail(CMU3DModelPrototype model)
    {
        if (model.ReferenceDirection is not {} index)
            return null;
        var suffix = ((RsiDirection) index).ToString();
        return model.ID.EndsWith(suffix, StringComparison.Ordinal)
            ? _models.GetValueOrDefault(model.ID[..^suffix.Length] + "Detail" + suffix)
            : null;
    }

    internal CMU3DModelPrototype? ScrubberLayer(string suffix) => _models.GetValueOrDefault("CMU3DMapAirScrubber"+suffix);
}
