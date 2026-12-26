using System.Numerics;
using Content.Shared.Buckle.Components;
using Content.Shared.CMU14.Dropship.MultiDeck;
using Content.Shared.CMU14.ThreeD;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly List<(EntityUid Seat,EntityUid Parent,RoofRect Foot,float Bottom)> _cabinFeet = [];
    private readonly List<(EntityUid Parent,RoofRect Part)> _cabinDecks = [];

    internal void CollectCabinDeck(EntityUid uid, CMU3DModelPrototype model, Vector2 center,
        float yaw, IReadOnlyList<CMU3DModelPart> parts)
    {
        var seat = model.ID.StartsWith("CMU3DMohawkCabinSeat",StringComparison.Ordinal);
        if (!seat && model.ID!="CMU3DMapLifeSupportVent" &&
            !(model.ID.StartsWith("CMU3DShellCMUMohawk",StringComparison.Ordinal) &&
              model.ReferenceState is "platform_decal" or "panel_half"))
            return;
        var parent = Transform(uid).ParentUid;
        var rotation = new Angle(yaw);
        foreach (var p in parts)
        {
            if (p.Shape!=CMU3DPartShape.Box || p.Pitch!=0 || seat && p.Label!="Floor mounting")
                continue;
            var middle = (p.Min+p.Max)*.5f;
            var half = (p.Max-p.Min)*.5f;
            var angle = yaw+p.YawRadians;
            var rect = new RoofRect(center+rotation.RotateVec(new Vector2(middle.X,middle.Y)),
                new Vector2(MathF.Cos(angle),MathF.Sin(angle)),new Vector2(half.X,half.Y),p.Max.Z);
            if (seat)
                _cabinFeet.Add((uid,parent,rect,p.Min.Z));
            else
                _cabinDecks.Add((parent,rect));
        }
    }

    internal void PlaceCabinFeet(Dictionary<EntityUid,Vector3> offsets)
    {
        foreach (var (uid,parent,foot,bottom) in _cabinFeet)
        foreach (var (host,part) in _cabinDecks)
        {
            if (host!=parent || !part.Intersects(foot))
                continue;
            offsets.TryGetValue(uid,out var offset);
            offset.Z=MathF.Max(offset.Z,part.Top-bottom);
            offsets[uid]=offset;
        }
    }

    internal bool TryCabinRiderMount(EntityUid rider, out Vector2 position, out float deck,
        CMU3DSceneCatalog? catalog=null)
    {
        position=default;
        deck=0;
        if (!TryComp<BuckleComponent>(rider,out var buckle) || buckle.BuckledTo is not {} seat ||
            !HasComp<MohawkSeatComponent>(seat) || !TryComp<StrapComponent>(seat,out var strap) ||
            !((IReadOnlySet<EntityUid>)strap.BuckledEntities).Contains(rider) || MetaData(seat).EntityPrototype?.ID is not {} source ||
            (catalog ?? _catalog)?.Resolve(source) is not { Exact:true } match ||
            !(match.Model.ID.StartsWith("CMU3DMohawkSeat",StringComparison.Ordinal) ||
              match.Model.ID.StartsWith("CMU3DMohawkCabinSeat",StringComparison.Ordinal)))
            return false;
        position=_transform.GetWorldPosition(seat)+_transform.GetWorldRotation(seat).RotateVec(match.Model.GroundOffset);
        if (_surfaceOffsets.TryGetValue(seat,out var offset))
            deck=offset.Z;
        return true;
    }
}
