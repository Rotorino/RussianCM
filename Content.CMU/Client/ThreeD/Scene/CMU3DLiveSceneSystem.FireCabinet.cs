using System.Numerics;
using Content.Client.Lock.Visualizers;
using Content.Shared.Cabinet;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Nutrition.Components;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private static bool IsFireAxeCabinet(CMU3DModelPrototype model) =>
        model.ReferenceRsi == "Structures/Wallmounts/fireaxe_cabinet.rsi" &&
        model.ID.StartsWith("CMU3DFireCabinetAxe", StringComparison.Ordinal);

    internal CMU3DSceneMatch? FireCabinetPose(CMU3DSceneCatalog catalog, CMU3DSceneMatch match,
        EntityUid uid, SpriteComponent sprite)
    {
        var model = match.Model;
        var family = model.ReferenceRsi switch
        {
            "CMU14/fireextingushercabinet.rsi" => "Hybrisa",
            "_RMC14/Structures/Wallmounts/extinguisher_cabinet.rsi" => "Marine",
            "_RMC14/Structures/Wallmounts/extinguisher_cabinet_alt.rsi" => "MarineAlt",
            "Structures/Wallmounts/extinguisher-cabinet.rsi" => "Station",
            "Structures/Wallmounts/fireaxe_cabinet.rsi" => "Axe",
            _ => null
        };
        if (!match.Exact || family == null || !HasComp<ItemCabinetComponent>(uid) || !sprite.Visible ||
            sprite.NoRotation || sprite.EnableDirectionOverride || sprite.SnapCardinals != (family == "Hybrisa") ||
            sprite.Color != Color.White || sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero ||
            sprite.Offset != model.SourceSpriteOffset || sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.LayerMapTryGet((uid, sprite), ItemCabinetVisuals.Layer, out var contentsIndex, false) ||
            !_sprites.LayerMapTryGet((uid, sprite), OpenableVisuals.Layer, out var doorIndex, false) ||
            contentsIndex <= 0 || doorIndex <= contentsIndex ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var frame, false) ||
            !_sprites.TryGetLayer((uid, sprite), contentsIndex, out var contents, false) ||
            !_sprites.TryGetLayer((uid, sprite), doorIndex, out var door, false))
            return null;
        var axe = family == "Axe";
        SpriteComponent.Layer? lamp = null;
        if (axe && (!_sprites.LayerMapTryGet((uid, sprite), LockVisualLayers.Lock, out var lampIndex, false) ||
                    lampIndex <= doorIndex || !_sprites.TryGetLayer((uid, sprite), lampIndex, out lamp, false)))
            return null;
        foreach (var layer in sprite.AllLayers)
            if (layer.Visible && layer != frame && layer != contents && layer != door && layer != lamp)
                return null;
        var directions = family == "Station" ? RsiDirectionType.Dir4 : RsiDirectionType.Dir1;
        bool SourceLayer(SpriteComponent.Layer layer, string state)
        {
            var sample = Snapshot(layer);
            return sample.State == state && sample.Frame == 0 && sample.IdentityTransform && sample.Color == Color.White &&
                   layer.ActualState?.RsiDirections == directions && layer.ActualState.DelayCount == 1 &&
                   layer.DirOffset == SpriteComponent.DirectionOffset.None && layer.CopyToShaderParameters == null &&
                   CMU3DSourceReference.Matches(sample.Rsi, model.ReferenceRsi);
        }
        var state = door.State.Name;
        if (state == null || !frame.Visible || !door.Visible ||
            !SourceLayer(frame, axe ? "cabinet" : "frame") || !SourceLayer(contents, axe ? "fireaxe" : "extinguisher") ||
            !SourceLayer(door, state))
            return null;
        if (axe)
        {
            if (state is not ("glass" or "glass-up") || lamp == null || lamp.Visible != (state == "glass") ||
                lamp.State.Name is not ("locked" or "unlocked") || lamp.ShaderPrototype != "unshaded" ||
                lamp.Texture != null || lamp.Color != Color.White || lamp.Scale != Vector2.One ||
                lamp.Rotation != Angle.Zero || lamp.Offset != Vector2.Zero || lamp.AnimationFrame != 0 ||
                lamp.ActualState?.RsiDirections != directions || lamp.ActualState.DelayCount != 1 ||
                lamp.DirOffset != SpriteComponent.DirectionOffset.None || lamp.CopyToShaderParameters != null ||
                !CMU3DSourceReference.Matches(((ISpriteLayer)lamp).ActualRsi?.Path.ToString(), model.ReferenceRsi))
                return null;
            var pose = !lamp.Visible ? "Open" : lamp.State.Name == "locked" ? "Locked" : "Unlocked";
            return catalog.WithFireCabinet(match, family, contents.Visible, state, pose);
        }
        if (state is not ("open" or "closed"))
            return null;
        return catalog.WithFireCabinet(match, family, contents.Visible, state);
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DSceneMatch? WithFireCabinet(CMU3DSceneMatch match, string family, bool occupied, string state,
        string? poseName = null)
    {
        var id = "CMU3DFireCabinet" + family + (occupied ? "Filled" : "Empty") +
                 (poseName ?? (state == "open" ? "Open" : "Closed")) + "South";
        if (!_models.TryGetValue(id, out var target) || !target.WallMounted ||
            target.ReferenceRsi != match.Model.ReferenceRsi || target.SourceSpriteOffset != match.Model.SourceSpriteOffset ||
            target.SourceDirections != match.Model.SourceDirections || target.ReferenceState != state ||
            !target.SpriteStates.TryGetValue(state, out var pose) || pose.Frames.Count != 1)
            return null;
        return match with { Model = target };
    }
}
