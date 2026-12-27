using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private const float CabinMargin = 1f/32;
    private const float CabinHeadroom = 1.875f;
    private const float CabinTolerance = .00001f;
    private readonly record struct CabinAssembly(EntityUid Parent,Vector2 Anchor,Vector2 Center,float Yaw,Box2[] Parts);
    private readonly List<CabinAssembly> _cabinAssemblies = [];

    private void PrepareCabinAssemblies(Vector2 origin)
    {
        _cabinAssemblies.Clear();
        foreach (var row in _ordered)
        {
            if (row.Meta.EntityPrototype?.ID is not {} source || !row.Sprite.Visible ||
                !HasComp<Content.Shared.CMU14.Dropship.MultiDeck.MohawkSeatComponent>(row.Uid) ||
                _catalog?.WithDirection(_catalog.Resolve(source),row.Yaw) is not { Exact:true } match ||
                !match.Model.ID.StartsWith("CMU3DMohawkCabinSeat",StringComparison.Ordinal) ||
                !TrySpriteParts(row.Sprite,match.Model,out _,out _))
                continue;
            var model=match.Model;
            var anchor=row.Position-origin;
            var center=anchor+CMU3DSceneLayout.GroundPivot(model,row.Yaw,row.Sprite.NoRotation);
            var yaw=CMU3DSceneLayout.RenderYaw(model,row.Yaw,row.Sprite.NoRotation,row.Sprite.SnapCardinals)+
                (float)row.Sprite.Rotation.Theta;
            AddCabinAssembly(Transform(row.Uid).ParentUid,model,anchor,center,yaw);
        }
    }

    internal void AddCabinAssembly(EntityUid parent,CMU3DModelPrototype model,Vector2 anchor,Vector2 center,float yaw)
    {
        var prints=model.SpriteStates.Values.SelectMany(s=>s.Frames[0].Parts)
            .Select(p=>new Box2(p.Min.X,p.Min.Y,p.Max.X,p.Max.Y)).Distinct().ToArray();
        _cabinAssemblies.Add(new(parent,anchor,center,yaw,prints));
    }

    private static bool IsCabinShell(CMU3DModelPart p) => p.Label.StartsWith("hull shell ",StringComparison.Ordinal) &&
        p.Surface==null && p.Shape==CMU3DPartShape.Box && p.Pitch==0 && p.Yaw==0;

    internal IReadOnlyList<CMU3DModelPart> RecessCabinHull(EntityUid parent,Vector2 center,float yaw,
        IReadOnlyList<CMU3DModelPart> parts)
    {
        List<Box2>? cuts=null;
        var toLocal=new Angle(-yaw);
        foreach (var seat in _cabinAssemblies)
        {
            if (seat.Parent!=parent || Vector2.DistanceSquared(seat.Center,center)>4 ||
                MathF.Abs(MathF.Sin(2*(seat.Yaw-yaw)))>CabinTolerance)
                continue;
            var relative=toLocal.RotateVec(seat.Center-center);
            var rotation=new Angle(seat.Yaw-yaw);
            var low=new Vector2(float.PositiveInfinity);
            var high=new Vector2(float.NegativeInfinity);
            var hits=false;
            foreach (var footprint in seat.Parts)
            {
                var a=relative+rotation.RotateVec(footprint.BottomLeft);
                var b=relative+rotation.RotateVec(footprint.TopRight);
                var l=Vector2.Min(a,b);
                var h=Vector2.Max(a,b);
                low=Vector2.Min(low,l);
                high=Vector2.Max(high,h);
                if (!hits)
                    foreach (var part in parts)
                        if (IsCabinShell(part) && MathF.Min(h.X,part.Max.X)-MathF.Max(l.X,part.Min.X)>CabinTolerance &&
                            MathF.Min(h.Y,part.Max.Y)-MathF.Max(l.Y,part.Min.Y)>CabinTolerance)
                        {
                            hits=true;
                            break;
                        }
            }
            if (hits)
            {
                var entry=toLocal.RotateVec(seat.Anchor-center);
                (cuts??=[]).Add(new Box2(Vector2.Min(entry,low-new Vector2(CabinMargin)),
                    Vector2.Max(entry,high+new Vector2(CabinMargin))));
            }
        }
        if (cuts==null)
            return parts;
        foreach (var cut in cuts.OrderBy(c=>c.Left).ThenBy(c=>c.Bottom).ThenBy(c=>c.Right).ThenBy(c=>c.Top))
        {
            var result=new List<CMU3DModelPart>();
            foreach (var part in parts)
                CutCabinShell(part,cut,result);
            parts=result;
        }
        return parts;
    }

    private static void CutCabinShell(CMU3DModelPart part,Box2 cut,List<CMU3DModelPart> result)
    {
        var a=part.Min;
        var b=part.Max;
        var l=MathF.Max(a.X,cut.Left);
        var r=MathF.Min(b.X,cut.Right);
        var bot=MathF.Max(a.Y,cut.Bottom);
        var top=MathF.Min(b.Y,cut.Top);
        var ceiling=MathF.Min(b.Z,CabinHeadroom);
        if (!IsCabinShell(part) || r-l<=CabinTolerance || top-bot<=CabinTolerance || ceiling-a.Z<=CabinTolerance)
        {
            result.Add(part);
            return;
        }
        Add(a,new(l,b.Y,ceiling));
        Add(new(r,a.Y,a.Z),new(b.X,b.Y,ceiling));
        Add(new(l,a.Y,a.Z),new(r,bot,ceiling));
        Add(new(l,top,a.Z),new(r,b.Y,ceiling));
        Add(new(a.X,a.Y,ceiling),b);

        void Add(Vector3 min,Vector3 max)
        {
            var d=max-min;
            if (d.X>CabinTolerance && d.Y>CabinTolerance && d.Z>CabinTolerance)
                result.Add(new CMU3DModelPart {Label=part.Label,Min=min,Max=max,Color=part.Color});
        }
    }
}
