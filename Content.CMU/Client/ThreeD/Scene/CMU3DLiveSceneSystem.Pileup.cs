using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool _visiblePileup;

    private bool TryPileup(CMU3DSceneCatalog catalog, EntityUid uid, SpriteComponent sprite,
        CMU3DModelPrototype model, out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || sprite.NoRotation || sprite.SnapCardinals || sprite.EnableDirectionOverride ||
            sprite.Offset != new Vector2(1.5f, 1) || sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var body, false) || !body.Visible ||
            body.CopyToShaderParameters != null || body.DirOffset != SpriteComponent.DirectionOffset.None ||
            body.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
            sprite.AllLayers.Any(l => l != body && l.Visible && (l.RsiState.IsValid || l.Texture != null)))
            return false;
        var pose = Snapshot(body);
        if (pose.Frame != 0 || pose.State != model.ReferenceState || !pose.IdentityTransform ||
            pose.Color != Color.White || !CMU3DSourceReference.Matches(pose.Rsi, model.ReferenceRsi) ||
            model.ReferencePrototype != "RMCCarPileup")
            return false;
        var assembled = new List<CMU3DModelPart>(model.Parts);
        for (var i = 1; i < 31; i++)
        {
            if (catalog.PileupSection($"CMU3DMapWreckPile{i}") is not { } section ||
                section.ReferencePrototype != model.ReferencePrototype || section.ReferenceState != pose.State ||
                section.ReferenceRsi != model.ReferenceRsi)
                return false;
            assembled.AddRange(section.Parts);
        }
        parts = assembled;
        key = model.ID;
        _visiblePileup = true;
        return true;
    }

    private void ClearPileupScrap(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var (uid, pile) in _hatSites)
        {
            if (!pile.Exact || pile.Model != "CMU3DMapWreckPile0" ||
                Math.Abs(_transform.GetWorldRotation(uid).Theta) >= .0001)
                continue;
            foreach (var (other, scrap) in _hatSites)
            {
                var (anchor, dx, dy) = scrap.Model switch
                {
                    "CMU3DDecorFloorScrapwoodSouth" => (0, -2, -6),
                    "CMU3DPlanetCaveFloorBoard20" => (0, -8, -6),
                    "CMU3DDecorFloorCardboardWest" => (2, 0, -8),
                    _ => (0, 0, 0)
                };
                var delta = scrap.Pivot - pile.Pivot;
                if (!scrap.Exact || dy == 0 || MathF.Abs(delta.X - anchor) + MathF.Abs(delta.Y) >= .001f ||
                    Transform(uid).ParentUid != Transform(other).ParentUid)
                    continue;
                offsets.TryGetValue(other, out var shift);
                offsets[other] = shift + new Vector3(dx / 32f, dy / 32f, 0);
            }
        }
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DModelPrototype? PileupSection(string id) => _models.GetValueOrDefault(id);
}
