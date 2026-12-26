using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Item;
using Robust.Client.GameObjects;
using StockDepth = Content.Shared.DrawDepth.DrawDepth;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly List<(EntityUid? Grid, CMU3DSceneSurface Surface)> _closedLids = [];
    private readonly List<(EntityUid Uid, Vector2 Position, float Yaw, IReadOnlyList<CMU3DModelPart> Parts)> _crateItems = [];

    private IReadOnlyList<CMU3DModelPart> FitStorageCrate(EntityUid uid, Vector2 anchor, string modelId,
        IReadOnlyList<CMU3DModelPart> parts)
    {
        var parent = Transform(uid).ParentUid;
        var delta = Vector3.Zero;
        foreach (var peer in _ordered)
        {
            if (peer.Uid == uid || !peer.Sprite.Visible || Vector2.DistanceSquared(peer.Position, anchor) > 1 ||
                peer.Meta.EntityPrototype is not { } proto || Transform(peer.Uid).ParentUid != parent ||
                _catalog?.Resolve(proto.ID) is not { Exact: true })
                continue;
            if (peer.Position != anchor)
            {
                if (modelId == "CMU3DMapStorageCrateSecureWeYa" && proto.ID == "RMCCrateMini" &&
                    MathF.Abs(peer.Yaw) < .0001f)
                {
                    var relative = peer.Position - anchor;
                    var shift = relative.X + .25f + .4375f + .002f;
                    if (shift is > 0 and <= .0625f && relative.Y is > -.265f and < .671f)
                        delta.X = Math.Max(delta.X, shift);
                }
                continue;
            }
            if (modelId == "CMU3DMapStorageCrateGeneric")
            {
                // The steel pan clears both side rails and rests on the V joints.
                if (proto.ID == "ConveyorBelt")
                    delta.Z = .152f;
                continue;
            }
            if (proto.ID == "CMCatwalkPrison")
                delta.Z = .037f;
            // The west-facing end reaches x=.28125, the crate side x=.4375.
            if (modelId == "CMU3DMapStorageCrateMedical" && proto.ID == "RMCRadiatorRed" && MathF.Sin(peer.Yaw) < -.99999f)
                delta.X = -.15825f;
        }
        if (delta == Vector3.Zero)
            return parts;
        // Both poses consist entirely of axis-aligned boxes. Translate the
        // well, lip and closed lid before collecting any surface contacts.
        var moved = new CMU3DModelPart[parts.Count];
        for (var i = 0; i < parts.Count; i++)
        {
            var part = parts[i];
            moved[i] = new CMU3DModelPart
            {
                Label = part.Label, Min = part.Min + delta, Max = part.Max + delta,
                Color = part.Color, Surface = part.Surface, SurfaceAxis = part.SurfaceAxis,
            };
        }
        return moved;
    }

    internal void BeginCrateContacts()
    {
        _closedLids.Clear();
        _crateItems.Clear();
    }

    internal void CollectCrateContact(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        Vector2 position, float yaw, IReadOnlyList<CMU3DModelPart> parts, bool exact)
    {
        if (exact && StorageCrate(model.ID) && sprite.DrawDepth == (int)StockDepth.Objects)
        {
            if (ClosedLid(uid, position, yaw, parts) is { } lid)
                _closedLids.Add((Transform(uid).ParentUid, lid));
        }
        else if (CrateForeground(uid, sprite))
            _crateItems.Add((uid, position, yaw, parts));
    }

    internal bool CrateForeground(EntityUid uid, SpriteComponent sprite) =>
        (sprite.DrawDepth == (int)StockDepth.Items || sprite.DrawDepth == (int)StockDepth.SmallObjects) && HasComp<ItemComponent>(uid);

    internal static CMU3DSceneSurface? ClosedLid(EntityUid uid, Vector2 position, float yaw, IReadOnlyList<CMU3DModelPart> parts)
    {
        foreach (var part in parts)
            if (part.Label == "Lid top" && part.Shape == CMU3DPartShape.Box && part.Yaw == 0 && part.Pitch == 0)
                return new CMU3DSceneSurface(uid, position, yaw, part.Min, part.Max);
        return null;
    }

    internal void PlaceCrateItems(Dictionary<EntityUid, Vector3> offsets)
    {
        if (_closedLids.Count == 0)
            return;
        foreach (var item in _crateItems)
        {
            if (_surfaceMountFallbacks.Contains(item.Uid))
                continue;
            var parent = Transform(item.Uid).ParentUid;
            offsets.TryGetValue(item.Uid, out var offset);
            var height = offset.Z;
            var position = item.Position + new Vector2(offset.X,offset.Y);
            var radius = 0f;
            foreach (var part in item.Parts)
            {
                part.Bounds(out var low, out var high);
                radius = MathF.Max(radius, new Vector2(MathF.Max(MathF.Abs(low.X),MathF.Abs(high.X)),
                    MathF.Max(MathF.Abs(low.Y),MathF.Abs(high.Y))).LengthSquared());
            }
            radius = MathF.Sqrt(radius);
            foreach (var (grid, lid) in _closedLids)
            {
                var reach = radius + new Vector2(MathF.Max(MathF.Abs(lid.Min.X),MathF.Abs(lid.Max.X)),
                    MathF.Max(MathF.Abs(lid.Min.Y),MathF.Abs(lid.Max.Y))).Length();
                if (grid == parent && Vector2.DistanceSquared(lid.Position, position) < reach*reach)
                    height = MathF.Max(height, CrateLidHeight(item.Parts, position, item.Yaw, lid));
            }
            if (height > offset.Z)
                offsets[item.Uid] = new Vector3(offset.X, offset.Y, height);
        }
    }

    internal static float CrateLidHeight(IReadOnlyList<CMU3DModelPart> parts, Vector2 position, float yaw, CMU3DSceneSurface lid, bool fitEachPart = false, float gap = .002f, float edgeTolerance = 0f)
    {
        var delta = position - lid.Position;
        var c = MathF.Cos(lid.Yaw);
        var s = MathF.Sin(lid.Yaw);
        var center = (lid.Min + lid.Max) / 2;
        var half = (lid.Max - lid.Min) / 2;
        var u = c*delta.X + s*delta.Y - center.X;
        var v = -s*delta.X + c*delta.Y - center.Y;
        var angle = yaw - lid.Yaw;
        var ca = MathF.Cos(angle);
        var sa = MathF.Sin(angle);
        var bottom = float.PositiveInfinity;
        var overlaps = false;
        var contactHeight = 0f;
        foreach (var part in parts)
        {
            part.Bounds(out var min, out _);
            bottom = MathF.Min(bottom, min.Z);
            if (overlaps && !fitEachPart)
                continue;
            var p = (part.Min + part.Max) / 2;
            var size = (part.Max - part.Min) / 2;
            var dx = u + ca*p.X - sa*p.Y;
            var dy = v + sa*p.X + ca*p.Y;
            var w = size.X*MathF.Abs(MathF.Cos(part.PitchRadians)) + size.Z*MathF.Abs(MathF.Sin(part.PitchRadians));
            var h = size.Y;
            c = MathF.Cos(angle + part.YawRadians);
            s = MathF.Sin(angle + part.YawRadians);
            overlaps = MathF.Abs(dx) + edgeTolerance < half.X + w*MathF.Abs(c) + h*MathF.Abs(s) &&
                       MathF.Abs(dy) + edgeTolerance < half.Y + w*MathF.Abs(s) + h*MathF.Abs(c) &&
                       MathF.Abs(c*dx+s*dy) + edgeTolerance < w + half.X*MathF.Abs(c) + half.Y*MathF.Abs(s) &&
                       MathF.Abs(-s*dx+c*dy) + edgeTolerance < h + half.X*MathF.Abs(s) + half.Y*MathF.Abs(c);
            if (overlaps && fitEachPart)
                contactHeight = Math.Max(contactHeight, lid.Max.Z - min.Z + gap);
        }
        return fitEachPart ? contactHeight : overlaps ? lid.Max.Z - bottom + gap : 0;
    }
}
