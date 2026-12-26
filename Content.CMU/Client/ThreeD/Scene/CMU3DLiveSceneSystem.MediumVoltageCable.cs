using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryMediumVoltageCable(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || sprite.NoRotation || sprite.SnapCardinals || sprite.EnableDirectionOverride ||
            sprite.Color != Color.White || sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var jacket, false) ||
            !_sprites.TryGetLayer((uid, sprite), 1, out var stripe, false))
            return false;
        foreach (var layer in sprite.AllLayers)
            if (layer.Visible && layer != jacket && layer != stripe)
                return false;
        var basis = Snapshot(jacket);
        var pattern = Snapshot(stripe);
        if (!basis.Visible || !pattern.Visible || !basis.IdentityTransform || !pattern.IdentityTransform ||
            basis.Color != Color.Yellow || pattern.Color != Color.White ||
            jacket.DirOffset != SpriteComponent.DirectionOffset.None || stripe.DirOffset != SpriteComponent.DirectionOffset.None ||
            jacket.CopyToShaderParameters != null || stripe.CopyToShaderParameters != null ||
            jacket.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
            stripe.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
            pattern.Frame != 0 || !CMU3DSourceReference.Matches(pattern.Rsi, model.ReferenceRsi) ||
            basis.State == null || !basis.State.StartsWith("mvcable_", StringComparison.Ordinal) ||
            pattern.State != "mvstripes_" + basis.State["mvcable_".Length..])
            return false;
        // The authored finish already contains the yellow multiplier on layer zero.
        return CMU3DSpriteAppearance.TryParts(model, basis with { Color = Color.White }, sprite.Offset, sprite.Scale,
            (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key);
    }
}
