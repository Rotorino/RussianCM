using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryWheelchair(CMU3DSceneCatalog catalog, EntityUid uid, SpriteComponent sprite,
        CMU3DModelPrototype model, out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || !sprite.NoRotation || sprite.SnapCardinals || sprite.EnableDirectionOverride ||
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
            model.ReferencePrototype != "RMCWheelchair")
            return false;
        var assembled = new List<CMU3DModelPart>(model.Parts);
        var count = model.ReferenceDirection switch { 0 => 3, 1 => 2, 2 or 3 => 4, _ => 0 };
        if (count == 0)
            return false;
        for (var i = 1; i < count; i++)
        {
            if (catalog.WheelchairSection($"{model.ID}{i}") is not { } section ||
                section.ReferencePrototype != model.ReferencePrototype || section.ReferenceState != pose.State ||
                section.ReferenceDirection != model.ReferenceDirection || section.ReferenceRsi != model.ReferenceRsi)
                return false;
            assembled.AddRange(section.Parts);
        }
        parts = assembled;
        key = model.ID;
        return true;
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DModelPrototype? WheelchairSection(string id) => _models.GetValueOrDefault(id);
}
