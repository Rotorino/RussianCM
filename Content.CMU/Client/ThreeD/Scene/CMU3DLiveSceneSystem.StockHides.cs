using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DSceneMatch? DroppedHide(string prototype, SpriteComponent sprite)
    {
        if (sprite.EnableDirectionOverride || sprite.Offset != System.Numerics.Vector2.Zero)
            return null;
        string? state = null;
        string? actualRsi = null;
        foreach (var layer in sprite.AllLayers)
        {
            if (!layer.Visible || state != null)
                return null;
            state = layer.RsiState.Name;
            actualRsi = layer.ActualRsi?.Path.ToString();
        }

        var id = (prototype, state) switch
        {
            ("MaterialHideCorgi", "cathide") => "CMU3DMapHideCat",
            ("MaterialHideBear", "alienhide") => "CMU3DMapHideAlien",
            ("MaterialHideBear", "chitin") => "CMU3DMapHideChitin",
            _ => null,
        };
        if (id == null || !_models.TryGetValue(id, out var model) || model.ReferenceRsi is not { } rsi ||
            !CMU3DSourceReference.Matches(actualRsi, rsi) ||
            !CMU3DSourceReference.Matches(sprite.BaseRSI?.Path.ToString(), rsi))
            return null;
        return new CMU3DSceneMatch(model, true, prototype);
    }
}

public sealed partial class CMU3DLiveSceneSystem
{
    private const string RunedCrown = "CMU3DSandstoneTempleRunedStructuralWall";
}
