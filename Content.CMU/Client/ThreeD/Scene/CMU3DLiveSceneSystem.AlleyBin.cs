using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Client.Utility;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryAlleyBin(CMU3DSceneCatalog catalog, EntityUid uid, SpriteComponent sprite,
        CMU3DModelPrototype model, out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || !sprite.NoRotation || sprite.SnapCardinals || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            sprite.Scale != Vector2.One || sprite.Offset != new Vector2(.5f, .5f) || sprite.Rotation != Angle.Zero ||
            sprite.Color != Color.White || model.ReferenceState is not ("blue" or "red") ||
            !_sprites.LayerMapTryGet((uid, sprite), "openLayer", out var index, false) || index != 1 ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var body, false) || !body.Visible ||
            body.State.Name != model.ReferenceState ||
            !_sprites.TryGetLayer((uid, sprite), index, out var lid, false) || lid.State.Name != model.ReferenceState + "-open")
            return false;
        foreach (var entry in sprite.AllLayers)
        {
            if (entry is not SpriteComponent.Layer layer || layer != body && layer != lid ||
                layer.ActualState?.RsiDirections != RsiDirectionType.Dir4 || layer.Scale != Vector2.One ||
                layer.Color != Color.White || layer.Texture != null || layer.Offset != Vector2.Zero ||
                layer.Rotation != Angle.Zero || layer.DirOffset != SpriteComponent.DirectionOffset.None ||
                layer.CopyToShaderParameters != null || !CMU3DSourceReference.Matches(Snapshot(layer).Rsi, model.ReferenceRsi) ||
                layer.Shader != null || layer.ShaderPrototype != null)
                return false;
        }

        // The open layer has two fully transparent frames. Its authored
        // composite retains the visible body at both of those timestamps.
        var selected = lid.Visible ? lid : body;
        var frame = selected.AnimationFrame;
        var state = selected.State.Name!;
        var result = new List<CMU3DModelPart>();
        for (var i = 0; i < 6; i++)
        {
            if (catalog.AlleyBinSection(model.ID[..^1] + i) is not { } section ||
                section.ReferenceDirection != model.ReferenceDirection || section.ReferenceRsi != model.ReferenceRsi ||
                !section.SpriteStates.TryGetValue(state, out var pose) ||
                pose.Frames.Count != selected.ActualState?.DelayCount || frame < 0 || frame >= pose.Frames.Count)
                return false;
            result.AddRange(pose.Frames[frame].Parts);
        }
        parts = result;
        key = $"{state}:{frame}";
        return true;
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DModelPrototype? AlleyBinSection(string id) => _models.GetValueOrDefault(id);
}
