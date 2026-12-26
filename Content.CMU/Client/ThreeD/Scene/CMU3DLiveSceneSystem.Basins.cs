using System.Linq;
using System.Numerics;
using Content.Shared.Chemistry;
using Content.Shared.Chemistry.Components;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryMopCart(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var layers = sprite.AllLayers.ToArray();
        if (!sprite.NoRotation || sprite.EnableDirectionOverride || sprite.SnapCardinals ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            sprite.Color != Color.White || layers.Length < 2 || layers.Skip(2).Any(l => l.Visible) ||
            !HasComp<SolutionContainerVisualsComponent>(sprite.Owner) ||
            !_sprites.LayerMapTryGet((sprite.Owner, sprite), SolutionContainerLayers.Fill, out var fill, false) ||
            fill != 1 || layers[0] is not SpriteComponent.Layer shell || layers[1] is not SpriteComponent.Layer liquid ||
            shell.State.Name != "mopbucket" || shell.CopyToShaderParameters != null ||
            shell.DirOffset != SpriteComponent.DirectionOffset.None ||
            shell.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
            !CMU3DSpriteAppearance.TryParts(model, Snapshot(shell), sprite.Offset, sprite.Scale,
                (float) sprite.Rotation.Theta, 1, 1, false, out parts, out key))
            return false;
        if (!liquid.Visible)
            return true;
        // The baked masks include the water tint. Other liquids keep their stock sprite.
        return liquid.Color == Color.FromHex("#0064C8") &&
            liquid.State.Name is "mopbucket_water-1" or "mopbucket_water-2" or "mopbucket_water-3" &&
            liquid.CopyToShaderParameters == null && liquid.DirOffset == SpriteComponent.DirectionOffset.None &&
            liquid.ActualState is { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } &&
            CMU3DSpriteAppearance.TryParts(model, Snapshot(liquid) with { Color = Color.White }, sprite.Offset,
                sprite.Scale, (float) sprite.Rotation.Theta, 1, 1, false, out parts, out key);
    }

    private bool TryBasin(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var layers = sprite.AllLayers.ToArray();
        if (sprite.Color != Color.White || sprite.EnableDirectionOverride || layers.Length != 2 ||
            !HasComp<SolutionContainerVisualsComponent>(sprite.Owner) ||
            !_sprites.LayerMapTryGet((sprite.Owner, sprite), SolutionContainerLayers.Fill, out var fill, false) ||
            fill != 1 || layers[0] is not SpriteComponent.Layer shell || layers[1] is not SpriteComponent.Layer water ||
            shell.State.Name != "sink" || shell.CopyToShaderParameters != null ||
            shell.DirOffset != SpriteComponent.DirectionOffset.None ||
            shell.ActualState is not { RsiDirections: RsiDirectionType.Dir4, DelayCount: 1 } ||
            !CMU3DSpriteAppearance.TryParts(model, Snapshot(shell), sprite.Offset, sprite.Scale,
                (float) sprite.Rotation.Theta, 4, 1, false, out var body, out var bodyKey))
            return false;
        if (!water.Visible)
        {
            parts = body;
            key = bodyKey;
            return true;
        }
        if (water.State.Name != "sink-fill-1" || water.CopyToShaderParameters != null ||
            water.DirOffset != SpriteComponent.DirectionOffset.None ||
            water.ActualState is not { RsiDirections: RsiDirectionType.Dir4, DelayCount: 1 } ||
            !CMU3DReagentTankAppearance.ValidColor(water.Color) ||
            !CMU3DSpriteAppearance.TryParts(model, Snapshot(water) with { Color = Color.White },
                sprite.Offset, sprite.Scale, (float) sprite.Rotation.Theta, 4, 1, false, out var liquid, out var fillKey))
            return false;
        var combined = body.ToList();
        foreach (var p in liquid)
            combined.Add(new CMU3DModelPart
            {
                Label = p.Label, Min = p.Min, Max = p.Max, Shape = p.Shape, Color = water.Color,
                Surface = p.Surface, SurfaceAxis = p.SurfaceAxis
            });
        parts = combined;
        key = $"{bodyKey}:{fillKey}:{water.Color.ToHex()}";
        return combined.Count <= 128;
    }
}
