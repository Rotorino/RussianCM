using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly List<(ShopFootprint Shape, string Model, EntityUid Parent, bool IsWreck)> _loaderWrecks = [];

    private bool TryLoaderWreck(CMU3DSceneCatalog catalog, EntityUid uid, SpriteComponent sprite,
        CMU3DModelPrototype model, out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || !sprite.NoRotation || sprite.EnableDirectionOverride ||
            sprite.Offset != Vector2.Zero || sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var body, false) || !body.Visible ||
            body.CopyToShaderParameters != null || body.DirOffset != SpriteComponent.DirectionOffset.None ||
            body.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
            sprite.AllLayers.Any(l => l != body && l.Visible && (l.RsiState.IsValid || l.Texture != null)))
            return false;
        var pose = Snapshot(body);
        if (pose.Frame != 0 || pose.State != model.ReferenceState || !pose.IdentityTransform ||
            pose.Color != Color.White || !CMU3DSourceReference.Matches(pose.Rsi, model.ReferenceRsi) ||
            !model.ID.EndsWith("Frame", StringComparison.Ordinal))
            return false;
        var stem = model.ID[..^5];
        if (catalog.WreckSection(stem + "Cab") is not {} cab ||
            catalog.WreckSection(stem + "Track") is not {} track)
            return false;
        parts = [..cab.Parts, ..model.Parts, ..track.Parts];
        key = stem;
        return true;
    }

    private void CollectLoaderWreck(EntityUid uid, string model, Vector2 position, float yaw,
        IReadOnlyList<CMU3DModelPart> parts)
    {
        var body = model.StartsWith("CMU3DMapCollapsedLoader", StringComparison.Ordinal);
        if (body || model is "CMU3DPlatformEdge" or "CMU3DMapRMCCrateMini" or
            "CMU3DHybrisaSpacePortReinforcedStructuralWall" or "CMU3DHybrisaEngineeringWall")
            _loaderWrecks.Add((new(uid, position, yaw, parts), model, Transform(uid).ParentUid, body));
    }

    private void FitLoaderWrecks(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var item in _loaderWrecks)
        {
            if (!item.IsWreck)
                continue;
            var shift = Vector3.Zero;
            var west = false;
            var east = false;
            foreach (var peer in _loaderWrecks)
            {
                if (peer.IsWreck || peer.Parent != item.Parent)
                    continue;
                var delta = peer.Shape.Position - item.Shape.Position;
                offsets.TryGetValue(peer.Shape.Uid, out var support);
                if (peer.Model == "CMU3DPlatformEdge")
                {
                    if (Math.Abs(delta.X) + Math.Abs(delta.Y) >= .001f)
                        continue;
                    west |= MathF.Sin(peer.Shape.Yaw) < -.999f;
                    east |= MathF.Sin(peer.Shape.Yaw) > .999f;
                }
                else if (peer.Model == "CMU3DMapRMCCrateMini")
                {
                    if (delta.X is > -.25f and < 0 && delta.Y is > -.25f and < 0)
                    {
                        shift.X = delta.X + support.X + .12f;
                        shift.Z = support.Z + peer.Shape.Parts.Max(p => p.Max.Z) + .0005f;
                    }
                }
                else if (Math.Abs(delta.X) < .25f && delta.Y is > .5f and < 1)
                {
                    var depth = peer.Model == "CMU3DHybrisaEngineeringWall" ? .573f : .5f;
                    shift.Y = Math.Min(shift.Y, delta.Y + support.Y - depth - .503f);
                }
            }
            if (west && east)
                shift.Z = .392f;
            if (shift != Vector3.Zero)
                offsets[item.Shape.Uid] = shift;
        }
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DModelPrototype? WreckSection(string id) => _models.GetValueOrDefault(id);
}
