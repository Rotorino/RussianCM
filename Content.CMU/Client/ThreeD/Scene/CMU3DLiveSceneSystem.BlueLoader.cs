using System.Linq;
using Content.Shared.Buckle.Components;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private const string BlueLoaderPrefix = "CMU3DMapBlueLoader0";

    private bool TryBlueLoader(CMU3DSceneCatalog catalog, EntityUid uid, SpriteComponent sprite,
        CMU3DModelPrototype model, out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || !sprite.NoRotation || sprite.EnableDirectionOverride ||
            sprite.Offset != Vector2.Zero || sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var body, false) || !body.Visible ||
            body.CopyToShaderParameters != null || body.DirOffset != SpriteComponent.DirectionOffset.None ||
            body.ActualState is not { RsiDirections: RsiDirectionType.Dir4, DelayCount: 1 } ||
            sprite.AllLayers.Any(l => l != body && l.Visible && (l.RsiState.IsValid || l.Texture != null)))
            return false;
        var pose = Snapshot(body);
        if (pose.Frame != 0 || pose.State != model.ReferenceState || !pose.IdentityTransform ||
            pose.Color != Color.White || !CMU3DSourceReference.Matches(pose.Rsi, model.ReferenceRsi) ||
            !TryComp<StrapComponent>(uid, out var strap) ||
            ((IReadOnlySet<EntityUid>)strap.BuckledEntities).Count != 0)
            return false;
        var assembled = new List<CMU3DModelPart>(model.Parts);
        var face = model.ID[BlueLoaderPrefix.Length..];
        for (var k = 1; k < 6; k++)
        {
            if (catalog.BlueSection($"CMU3DMapBlueLoader{k}{face}") is not { } section ||
                section.ReferenceDirection != model.ReferenceDirection || section.ReferenceState != pose.State ||
                section.ReferenceRsi != model.ReferenceRsi)
                return false;
            assembled.AddRange(section.Parts);
        }
        parts = assembled;
        key = model.ID + ":open";
        return true;
    }

    private void FitBlueLoaders(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var (uid, site) in _hatSites)
        {
            if (!site.Exact || site.Model != BlueLoaderPrefix + "South")
                continue;
            var parent = Transform(uid).ParentUid;
            var pump = false;
            var west = false;
            var dy = 0f;
            foreach (var (other, peer) in _hatSites)
            {
                if (!peer.Exact || peer.Model is not ("CMU3DSolarisReinforcedStructuralWall" or
                    "CMU3DFloorVentPumpEast" or "CMU3DHybrisaSpacePortReinforcedStructuralWall") ||
                    Transform(other).ParentUid != parent)
                    continue;
                var delta = peer.Pivot - site.Pivot;
                if (peer.Model == "CMU3DSolarisReinforcedStructuralWall")
                    west |= MathF.Abs(delta.X + 1) + MathF.Abs(delta.Y) < .001f;
                else if (peer.Model == "CMU3DFloorVentPumpEast")
                    pump |= MathF.Abs(delta.X) + MathF.Abs(delta.Y) < .001f;
                else if (MathF.Abs(delta.X) < .25f && delta.Y is > .5f and < .802f)
                    dy = MathF.Min(dy, delta.Y - .802f);
            }
            if (pump && west)
                offsets[uid] = new(.502f, -.51f, 0);
            else if (dy < 0)
                offsets[uid] = new(0, dy, 0);
        }
    }
}



public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DModelPrototype? BlueSection(string id) => _models.GetValueOrDefault(id);
}
