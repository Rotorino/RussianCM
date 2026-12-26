using System.Numerics;
using Content.Shared.Chemistry;
using Content.Shared.Nutrition.Components;
using Content.Shared.Chemistry.Components;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TrySolutionGlassParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,float yaw,
        out IReadOnlyList<CMU3DModelPart> parts, out string key,out Vector2 translation)
    {
        parts = [];
        key = string.Empty;
        translation = default;
        if (sprite.Offset != Vector2.Zero)
        {
            var translatedVessel = (model.ID, MetaData(uid).EntityPrototype?.ID) is
                ("CMU3DRMCDrinkGlass", "RMCDrinkGlass") or ("CMU3DMapPaperCup", "RMCPaperCup");
            if (!translatedVessel ||
                !model.UseEntityRotation || model.Placement!="surface" || !float.IsFinite(yaw) ||
                !float.IsFinite(sprite.Offset.X) || !float.IsFinite(sprite.Offset.Y) ||
                MathF.Abs(sprite.Offset.X)>32 || MathF.Abs(sprite.Offset.Y)>32)
                return false;
            translation=CMU3DSpriteAppearance.RotateOffset(sprite.Offset,yaw);
        }
        if (CMU3DSolutionGlassAppearance.HasClosure(model.ReferenceRsi) &&
            (!_sprites.LayerMapTryGet((uid, sprite), OpenableVisuals.Layer, out var closure, false) || closure != 0))
            return false;
        var mappedBase = _sprites.LayerMapTryGet((uid, sprite), SolutionContainerLayers.Base, out var baseIndex, false);
        if (CMU3DSolutionGlassAppearance.HasUnmappedBase(model.ReferenceRsi) ? mappedBase : !mappedBase || baseIndex != 0)
            return false;
        if (!HasComp<SolutionContainerVisualsComponent>(uid) ||
            sprite.NoRotation != (model.ReferenceRsi == CMU3DSolutionGlassAppearance.Tanks) || sprite.SnapCardinals ||
            sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count > 0 ||
            !CMU3DReagentTankAppearance.ValidSpriteColor(sprite.Color) ||
            !_sprites.LayerMapTryGet((uid, sprite), SolutionContainerLayers.Fill, out var fillIndex, false) || fillIndex != 1)
            return false;
        var overlay = _sprites.LayerMapTryGet((uid, sprite), SolutionContainerLayers.Overlay, out var overlayIndex, false);
        if (model.ReferenceRsi == CMU3DSolutionGlassAppearance.MedicalBottle)
        {
            // The third layer is an independent lid, not a solution overlay.
            if (overlay || !_sprites.LayerMapTryGet((uid, sprite), OpenableVisuals.Layer, out var lid, false) || lid != 2)
                return false;
            overlay = true;
            overlayIndex = lid;
        }
        if (overlay && overlayIndex != 2)
            return false;
        List<CMU3DButtonLayer> samples = [];
        foreach (var layer in sprite.AllLayers)
        {
            if (samples.Count >= (overlay ? 3 : 2) || layer is not SpriteComponent.Layer actual ||
                actual.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                actual.CopyToShaderParameters != null || actual.DirOffset != SpriteComponent.DirectionOffset.None)
                return false;
            samples.Add(Snapshot(actual));
        }
        if (samples.Count != (overlay ? 3 : 2))
            return false;
        return CMU3DSolutionGlassAppearance.TryParts(model, samples, out parts, out key);
    }
}
