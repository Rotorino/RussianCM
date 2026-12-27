using System.Linq;
using System.Numerics;
using Content.Client.Atmos.EntitySystems;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Atmos.Components;
using Content.Shared.SubFloor;
using Robust.Client.GameObjects;
using Robust.Client.Utility;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private static readonly string[] PipeLanes =
        ["Structures/Piping/Atmospherics/pipe.rsi", "Structures/Piping/Atmospherics/pipe_alt1.rsi",
         "Structures/Piping/Atmospherics/pipe_alt2.rsi"];
    private const string ManifoldRsi = "Structures/Piping/Atmospherics/manifold.rsi";
    private static readonly string[] ManifoldCollars = ["pipeConnector","pipeConnector_alt1","pipeConnector_alt2"];
    private static readonly (string Key, SpriteComponent.DirectionOffset Offset)[] PipeCollars =
        [("NorthConnection",SpriteComponent.DirectionOffset.Flip), ("SouthConnection",SpriteComponent.DirectionOffset.None),
         ("WestConnection",SpriteComponent.DirectionOffset.Clockwise), ("EastConnection",SpriteComponent.DirectionOffset.CounterClockwise)];
    private readonly Dictionary<EntityUid,int> _gasPipeRanks=[];
    private readonly List<(EntityUid Id, string Layer, float Top)> _riserLayers = [];

    internal void RecordRiserLayer(EntityUid uid, string? owner, CMU3DModelPrototype model,
        IReadOnlyList<CMU3DModelPart> parts)
    {
        var layer = owner switch
        {
            "CMUPipeRiserUp" or "CMUPipeRiserDown" when model.ReferenceState == "pipeFourway" => "pipe",
            "CMCatwalk" when model.ID == "CMU3DMetalCatwalk" => "grate",
            "RMCCableHeavy" when model.ID == "CMU3DReduxRMCCableHeavy" => "wire",
            _ => null,
        };
        if (layer != null && parts.Count > 0)
            _riserLayers.Add((uid, layer, parts.Max(p => p.Max.Z)));
    }

    internal void PlaceRiserLayers(Dictionary<EntityUid, Vector3> offsets)
    {
        if (!_riserLayers.Any(e => e.Layer == "pipe"))
            return;
        // DrawDepth orders ThickWire below ThinPipe below FloorTiles.
        foreach (var group in _riserLayers.GroupBy(e => Transform(e.Id).Coordinates))
        {
            var pipe = group.LastOrDefault(e => e.Layer == "pipe");
            if (pipe.Layer == null)
                continue;
            var wire = group.LastOrDefault(e => e.Layer == "wire");
            var grate = group.LastOrDefault(e => e.Layer == "grate");
            if (wire.Layer != null)
                offsets[pipe.Id] = offsets.GetValueOrDefault(pipe.Id) +
                    Vector3.UnitZ * (wire.Top + offsets.GetValueOrDefault(wire.Id).Z + .002f);
            if (grate.Layer != null)
                offsets[grate.Id] = offsets.GetValueOrDefault(grate.Id) +
                    Vector3.UnitZ * (pipe.Top + offsets.GetValueOrDefault(pipe.Id).Z + .002f);
        }
    }

    private readonly Dictionary<Robust.Shared.Map.EntityCoordinates, (RsiDirection Facing, bool Valve)> _binaryCrossings = [];

    private void CollectBinaryCrossing(CMU3DSceneCatalog catalog, EntityUid uid)
    {
        if (MetaData(uid).EntityPrototype?.ID is not ("GasPressurePump" or "CMUGasPressurePump" or "GasValve" or "CMUGasValve"))
            return;
        var yaw = (float)_transform.GetWorldRotation(uid).Theta;
        if (MathF.Abs(MathF.IEEERemainder(yaw, MathF.PI / 2)) > .00001f ||
            catalog.WithDirection(catalog.Resolve(MetaData(uid).EntityPrototype!.ID), yaw) is not { Exact:true } match ||
            !TryGasPipe(catalog, uid, Comp<SpriteComponent>(uid), match.Model, yaw, out _, out var key) ||
            !key.Contains(":CMU3DMapGasPipeStraight", StringComparison.Ordinal))
            return;
        var valve = key.StartsWith("pumpManualValveOn:", StringComparison.Ordinal);
        if (valve || key.StartsWith("pumpPressure", StringComparison.Ordinal))
            _binaryCrossings[Transform(uid).Coordinates] = (SourceCardinal(yaw), valve);
    }

    internal IReadOnlyList<CMU3DModelPart> FitBinaryCrossing(EntityUid uid, float yaw, string model,
        IReadOnlyList<CMU3DModelPart> parts, ref string key)
    {
        if (model is not ("CMU3DMapAtmosDeviceFanDirectional" or "CMU3DReduxCableApcExtension") ||
            !_binaryCrossings.TryGetValue(Transform(uid).Coordinates, out var support))
            return parts;

        var fan = model == "CMU3DMapAtmosDeviceFanDirectional";
        var horizontal = support.Facing == RsiDirection.South;
        float rise;
        if (fan)
        {
            if (support.Valve || support.Facing is not (RsiDirection.East or RsiDirection.West) ||
                MathF.Abs(MathF.IEEERemainder(yaw + MathF.PI / 2, MathF.Tau)) > .00001f)
                return parts;
            rise = support.Facing == RsiDirection.West ? .163f : .15645f;
        }
        else
        {
            if (!support.Valve || support.Facing is not (RsiDirection.South or RsiDirection.East) ||
                MathF.Abs(MathF.IEEERemainder(yaw, MathF.Tau)) > .00001f ||
                !key.StartsWith(horizontal ? "lvcable_12:" : "lvcable_3:", StringComparison.Ordinal))
                return parts;
            rise = (horizontal ? .244f : .15645f) - .006f;
        }

        key += $":over:{support.Facing}";
        var result = new List<CMU3DModelPart>();
        foreach (var p in parts)
        {
            var low = horizontal ? p.Min.X : p.Min.Y;
            var high = horizontal ? p.Max.X : p.Max.Y;
            if (fan)
            {
                var lift = Vector3.UnitZ * rise;
                result.Add(new CMU3DModelPart { Label=p.Label, Min=p.Min+lift, Max=p.Max+lift, Shape=p.Shape, Color=p.Color });
                continue;
            }
            if (p.Shape != (horizontal ? CMU3DPartShape.CylinderX : CMU3DPartShape.CylinderY) || low >= 0 || high <= 0)
            {
                result.Add(p);
                continue;
            }
            void Segment(float a, float b, float z, float top, CMU3DPartShape shape)
            {
                result.Add(new CMU3DModelPart
                {
                    Label = p.Label, Shape = shape, Color = p.Color,
                    Min = horizontal ? new Vector3(a,p.Min.Y,z) : new Vector3(p.Min.X,a,z),
                    Max = horizontal ? new Vector3(b,p.Max.Y,top) : new Vector3(p.Max.X,b,top),
                });
            }
            const float bend = .15625f;
            Segment(low, -bend, p.Min.Z, p.Max.Z, p.Shape);
            Segment(bend, high, p.Min.Z, p.Max.Z, p.Shape);
            Segment(-bend, bend, p.Min.Z+rise, p.Max.Z+rise, p.Shape);
            Segment(-bend-.029f, -bend+.029f, .035f, .035f+rise, CMU3DPartShape.CylinderZ);
            Segment(bend-.029f, bend+.029f, .035f, .035f+rise, CMU3DPartShape.CylinderZ);
        }
        return result;
    }


    internal void RankGasPipes(CMU3DSceneCatalog catalog,IEnumerable<EntityUid> candidates)
    {
        _gasPipeRanks.Clear();
        _binaryCrossings.Clear();
        var groups=candidates.Where(uid=>HasComp<PipeAppearanceComponent>(uid)).GroupBy(uid=>Transform(uid).Coordinates);
        foreach (var group in groups)
        {
            foreach (var uid in group)
                CollectBinaryCrossing(catalog, uid);
            if (!group.Skip(1).Any())
                continue;
            var previous=new List<(IReadOnlyList<CMU3DModelPart> Parts,int Rank)>();
            var peers=group.Select(uid=>(Uid:uid,Sprite:Comp<SpriteComponent>(uid),
                Yaw:(float)_transform.GetWorldRotation(uid).Theta));
            foreach (var c in peers.OrderBy(c=>c.Sprite.DrawDepth).ThenBy(c=>c.Sprite.RenderOrder)
                         .ThenBy(c=>MathF.Round(MathF.Abs(MathF.Cos(c.Yaw))+MathF.Abs(MathF.Sin(c.Yaw)),6)).ThenBy(c=>c.Uid))
            {
                if (MetaData(c.Uid).EntityPrototype?.ID is not {} id || catalog.Resolve(id) is not { Exact:true } match ||
                    !match.Model.ID.StartsWith("CMU3DMapGasPipe",StringComparison.Ordinal) ||
                    !TryGasPipe(catalog,c.Uid,c.Sprite,match.Model,c.Yaw,out var parts,out _))
                    continue;
                var rank=0;
                foreach (var (other,level) in previous)
                {
                    if (parts.Any(p=>p.Surface==null && other.Any(q=>q.Surface==null &&
                        MathF.Min(p.Max.X,q.Max.X)-MathF.Max(p.Min.X,q.Min.X)>1e-5f &&
                        MathF.Min(p.Max.Y,q.Max.Y)-MathF.Max(p.Min.Y,q.Min.Y)>1e-5f)))
                        rank=Math.Max(rank,level+1);
                }
                if (rank>0)
                    _gasPipeRanks[c.Uid]=rank;
                previous.Add((parts,rank));
            }
        }
    }

    private bool MatchesHunterPipe(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model)
    {
        if (!sprite.Visible || !sprite.NoRotation || !sprite.EnableDirectionOverride ||
            model.ReferenceDirection is not { } direction || sprite.DirectionOverride != ((RsiDirection)direction).Convert() ||
            sprite.Offset != Vector2.Zero || sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.LayerMapTryGet((uid, sprite), PipeVisualLayers.Pipe, out var index, false) ||
            !_sprites.TryGetLayer((uid, sprite), index, out var layer, false) ||
            !layer.Visible || layer.CopyToShaderParameters != null || layer.AnimationFrame != 0 ||
            layer.DirOffset != SpriteComponent.DirectionOffset.None)
            return false;
        var pose = Snapshot(layer);
        return pose.IdentityTransform && pose.State == model.ReferenceState && pose.Color == Color.White &&
               CMU3DSourceReference.Matches(pose.Rsi, model.ReferenceRsi) &&
               !sprite.AllLayers.Any(l => l != layer && l.Visible && (l.RsiState.IsValid || l.Texture != null));
    }

    internal bool TryGasPipe(CMU3DSceneCatalog catalog, EntityUid uid, SpriteComponent sprite,
        CMU3DModelPrototype model, float yaw, out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts=[];
        key=string.Empty;
        if (!sprite.Visible || TryComp<SubFloorHideComponent>(uid,out var subfloor) && subfloor.OriginalDrawDepth.HasValue ||
            sprite.EnableDirectionOverride || sprite.NoRotation || sprite.SnapCardinals ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count!=0 || sprite.Offset!=Vector2.Zero ||
            sprite.Scale!=Vector2.One || sprite.Rotation!=Angle.Zero || sprite.Color.A!=1 ||
            !_sprites.LayerMapTryGet((uid,sprite),PipeVisualLayers.Pipe,out var baseIndex,false) ||
            !_sprites.TryGetLayer((uid,sprite),baseIndex,out var barrel,false) ||
            barrel.DirOffset!=SpriteComponent.DirectionOffset.None)
            return false;

        var output=new List<CMU3DModelPart>();
        var visible=0;
        var binary=model.ID.StartsWith("CMU3DMapBinary",StringComparison.Ordinal);
        if (binary)
        {
            if (!_sprites.LayerMapTryGet((uid,sprite),SubfloorLayers.FirstLayer,out var index,false) ||
                index<=baseIndex || !_sprites.TryGetLayer((uid,sprite),index,out var control,false) ||
                control.CopyToShaderParameters!=null || control.DirOffset!=SpriteComponent.DirectionOffset.None ||
                control.ActualState is not { RsiDirections:RsiDirectionType.Dir4 } animation ||
                !CMU3DSpriteAppearance.TryParts(model,Snapshot(control),Vector2.Zero,Vector2.One,0,4,
                    animation.DelayCount,false,out var controlParts,out key))
                return false;
            output.AddRange(controlParts);
            key+=":";
            visible++;
            if (!barrel.Visible)
            {
                parts=output;
                return !sprite.AllLayers.Any(layer=>layer!=control && layer.Visible &&
                    (layer.RsiState.IsValid || layer.Texture!=null));
            }
        }
        var state=binary ? "pipeStraight" : model.ReferenceState;
        if (!ValidPipeLayer(barrel) || barrel.State.Name!=state)
            return false;
        var manifold=state=="pipeManifold";
        var source=Snapshot(barrel).Rsi;
        var lane=manifold && CMU3DSourceReference.Matches(source,ManifoldRsi) ? 0 :
            manifold ? -1 : Array.FindIndex(PipeLanes,rsi=>CMU3DSourceReference.Matches(source,rsi));
        var facing=SourceCardinal(yaw);
        if (lane<0 || binary && lane!=0 || catalog.GasPipeBody(state!,lane,facing) is not {} body)
            return false;
        AppendPipeParts(output,body.Parts,barrel.Color);
        key+=$"{body.ID}:{barrel.Color.ToHex()}";
        visible++;
        foreach (var (name,offset) in PipeCollars)
        {
            for (var i=0; i<PipeLanes.Length; i++)
            {
                if (!_sprites.LayerMapTryGet((uid,sprite),name+i,out var index,false) ||
                    !_sprites.TryGetLayer((uid,sprite),index,out var collar,false) || !collar.Visible)
                    continue;
                if (index<=baseIndex || collar.DirOffset!=offset || !ValidPipeLayer(collar) ||
                    collar.State.Name!=(manifold ? ManifoldCollars[i] : "pipeConnector") ||
                    !CMU3DSourceReference.Matches(Snapshot(collar).Rsi,manifold ? ManifoldRsi : PipeLanes[i]) ||
                    catalog.GasPipeSleeve(i,facing.OffsetRsiDir(offset),manifold) is not {} sleeve)
                    return false;
                visible++;
                AppendPipeParts(output,sleeve.Parts,collar.Color);
                key+=$":{sleeve.ID}:{collar.Color.ToHex()}";
            }
        }
        if (sprite.AllLayers.Count(layer=>layer.Visible && (layer.RsiState.IsValid || layer.Texture!=null))!=visible)
            return false;
        if (_gasPipeRanks.TryGetValue(uid,out var rank))
        {
            parts=CrossingPipeParts(output,rank);
            key+=$":crossing:{rank}";
        }
        else
            parts=output;
        return true;
    }

    internal static IReadOnlyList<CMU3DModelPart> CrossingPipeParts(IReadOnlyList<CMU3DModelPart> parts,int rank)
    {
        var lift=new Vector3(0,0,.16f*rank);
        var raised=new List<CMU3DModelPart>(parts.Count);
        foreach (var p in parts)
        {
            raised.Add(new CMU3DModelPart {Label=p.Label,Min=p.Min+lift,Max=p.Max+lift,
                Color=p.Color,Shape=p.Shape,Surface=p.Surface,SurfaceAxis=p.SurfaceAxis});
            if (p.Label is not ("Connection sleeve" or "Manifold branch"))
                continue;
            var l=p.Min.X;
            var b=p.Min.Y;
            var r=p.Max.X;
            var t=p.Max.Y;
            const float pixel=1/32f;
            if (p.Shape==CMU3DPartShape.CylinderX)
            {
                (l,r)=l<=-.49999f ? (l,l+pixel) : (r-pixel,r);
                b+=pixel;
                t-=pixel;
            }
            else if (p.Shape==CMU3DPartShape.CylinderY)
            {
                (b,t)=b<=-.49999f ? (b,b+pixel) : (t-pixel,t);
                l+=pixel;
                r-=pixel;
            }
            else continue;
            var middle=(p.Min.Z+p.Max.Z)/2;
            raised.Add(new CMU3DModelPart {Label="Crossover coupling",Min=new(l,b,middle-.02f),
                Max=new(r,t,middle+lift.Z),Color=p.Color});
        }
        return raised;
    }

    private static bool ValidPipeLayer(SpriteComponent.Layer layer) =>
        layer.Visible && layer.Color.A==1 && Snapshot(layer).IdentityTransform && layer.CopyToShaderParameters==null &&
        layer.ActualState is { RsiDirections:RsiDirectionType.Dir4, DelayCount:1 } && layer.AnimationFrame==0;

    private static void AppendPipeParts(List<CMU3DModelPart> result,IReadOnlyList<CMU3DModelPart> parts,Color tint)
    {
        foreach (var part in parts)
            result.Add(tint==Color.White ? part : new CMU3DModelPart
            {
                Label=part.Label, Shape=part.Shape, Min=part.Min, Max=part.Max,
                Color=part.Color*tint, Surface=part.Surface, SurfaceAxis=part.SurfaceAxis,
            });
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DModelPrototype? GasPipeBody(string state,int lane,RsiDirection facing) =>
        _models.GetValueOrDefault("CMU3DMapGasPipe"+state["pipe".Length..]+(lane==0 ? "" : $"Alt{lane}")+facing);

    internal CMU3DModelPrototype? GasPipeSleeve(int lane,RsiDirection facing,bool manifold) =>
        _models.GetValueOrDefault((manifold ? "CMU3DMapGasManifoldSleeve" : "CMU3DMapGasSleeve")+$"{lane}{facing}");
}
