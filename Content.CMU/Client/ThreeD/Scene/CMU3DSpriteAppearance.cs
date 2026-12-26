using System.Numerics;
using Content.Shared.CMU14.ThreeD;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Use the current source RSI frame without replacing its timing, fade owner or unknown layers.</summary>
public static class CMU3DSpriteAppearance
{
    public static Vector2 RotateOffset(Vector2 local, float entityYaw)
    {
        var (sin, cos) = MathF.SinCos(entityYaw);
        return new Vector2(local.X * cos - local.Y * sin, local.X * sin + local.Y * cos);
    }

    /// <summary>Keep rotating-source support explicit; unknown source rendering still uses the sprite.</summary>
    public static bool SupportsRotation(CMU3DModelPrototype model, bool noRotation, bool snapCardinals,
        bool specialRendering)
    {
        var opening = model.FloorOpening != null || model.CeilingOpening != null;
        if (model.SourceSpriteRotates)
            return !opening && model.SpriteStates.Count > 0 && !noRotation && !specialRendering &&
                   snapCardinals == (model.ID.StartsWith("CMU3DMapDeckStand", StringComparison.Ordinal) ||
                                     model.ID is "CMU3DMapRMCComputerFrameUnfinished" or "CMU3DShipMedbayDispenser" or "CMU3DShipLabDispenser" or "CMU3DShipCellCharger" or "CMU3DShipMicrowave" or "CMU3DShipSmartFridge" or "CMU3DShipPrintCMPosterMissApril35" or "CMU3DMapShipGrinderLarge" or
                                         "CMU3DMapSkidGenerator");
        return noRotation || opening;
    }

    public static bool TryParts(CMU3DModelPrototype model, CMU3DButtonLayer layer,
        Vector2 offset, Vector2 scale, float rotation, int directions, int sourceFrameCount, bool extraVisibleLayer,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (model.BakedSpriteTint != Color.White || extraVisibleLayer || offset != model.SourceSpriteOffset || scale != Vector2.One || rotation != 0 ||
            !layer.Visible || !layer.IdentityTransform || layer.Color != (model.SourcePinnedFacing ? model.ReferenceTint : Color.White) ||
            model.SourceDirections is not (1 or 4 or 8) || directions != model.SourceDirections ||
            directions > 1 && (model.ReferenceDirection == null || model.ReferenceDirection < 0 ||
                               model.ReferenceDirection >= directions || !model.SourcePinnedFacing && model.DirectionalModels.Length != directions) ||
            string.IsNullOrEmpty(model.ReferenceRsi) || layer.Rsi == null ||
            !CMU3DSourceReference.Matches(layer.Rsi, model.ReferenceRsi) ||
            layer.State == null || model.SpriteStates.Count is < 1 or > 32 ||
            !model.SpriteStates.TryGetValue(layer.State, out var state) ||
            state.Frames.Count is < 1 or > 64 || state.Delays.Count != state.Frames.Count || sourceFrameCount != state.Frames.Count ||
            layer.Frame < 0 || layer.Frame >= state.Frames.Count)
            return false;
        foreach (var delay in state.Delays)
        {
            if (!float.IsFinite(delay) || delay <= 0)
                return false;
        }
        var frame = state.Frames[layer.Frame].Parts;
        if (frame.Count is < 1 or > 128)
            return false;
        foreach (var part in frame)
        {
            if (!part.Valid)
                return false;
        }
        parts = frame;
        key = $"{layer.State}:{layer.Frame}";
        return true;
    }
}
