using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Client.Utility;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal static bool IsFieldBed(string id) =>
        id.StartsWith("CMU3DMapFieldBed", StringComparison.Ordinal) ||
        id.StartsWith("CMU3DHunterShelfCMUHunterShipPlacedRollerBedSpawnFoldedBedroll", StringComparison.Ordinal);

    internal bool MatchesFieldBed(SpriteComponent sprite, CMU3DModelPrototype model)
    {
        var owner = model.ReferencePrototype;
        if (owner == null || MetaData(sprite.Owner).EntityPrototype?.ID != owner)
            return false;
        var pinned = owner.StartsWith("CMUHunterShipPlaced", StringComparison.Ordinal);
        if (!sprite.Visible || !sprite.NoRotation || sprite.EnableDirectionOverride != pinned ||
            sprite.SnapCardinals || sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero || sprite.Color != Color.White ||
            Vector2.Distance(sprite.Offset, model.GroundOffset) > 0.00009f)
            return false;

        var found = false;
        foreach (var entry in sprite.AllLayers)
        {
            // Pinned rolls reserve blank visualizer slots beside the printed layer.
            if (!entry.Visible || !entry.RsiState.IsValid && entry.Texture == null)
                continue;
            if (found || entry is not SpriteComponent.Layer layer || layer.ActualState == null ||
                layer.State.Name != model.ReferenceState ||
                !CMU3DSourceReference.Matches(layer.ActualRsi?.Path.ToString(), model.ReferenceRsi) ||
                !Snapshot(layer).IdentityTransform || layer.Color != Color.White ||
                layer.DirOffset != SpriteComponent.DirectionOffset.None || layer.CopyToShaderParameters != null ||
                pinned && (int)sprite.DirectionOverride.Convert(layer.ActualState.RsiDirections) != model.ReferenceDirection)
                return false;
            found = true;
        }
        return found;
    }
}
