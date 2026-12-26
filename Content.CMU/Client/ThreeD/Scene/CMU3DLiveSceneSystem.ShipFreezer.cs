using System.Linq;
using Content.Client.Atmos.EntitySystems;
using Content.Client.Power;
using Content.Client.Wires.Visualizers;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryShipFreezer(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        float yaw, out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        Entity<SpriteComponent?> entity = (uid, sprite);
        var layers = sprite.AllLayers.ToArray();
        if (sprite.Color != Color.White || sprite.NoRotation || !sprite.SnapCardinals ||
            sprite.EnableDirectionOverride || !sprite.GranularLayersRendering ||
            _sprites.GetPostShaders(sprite).Count != 0 || layers.Length != 3 ||
            !_sprites.LayerMapTryGet(entity, PowerDeviceVisualLayers.Powered, out var housing, false) || housing != 0 ||
            !_sprites.LayerMapTryGet(entity, WiresVisualLayers.MaintenancePanel, out var cover, false) || cover != 1 ||
            !_sprites.LayerMapTryGet(entity, PipeVisualLayers.Pipe, out var connector, false) || connector != 2 ||
            !layers[0].Visible)
            return false;
        var result = new List<CMU3DModelPart>();
        for (var i = 0; i < layers.Length; i++)
        {
            if (!layers[i].Visible)
                continue;
            if (layers[i] is not SpriteComponent.Layer layer ||
                layer.DirOffset != SpriteComponent.DirectionOffset.None || layer.CopyToShaderParameters != null ||
                layer.ActualState is not { } state || layer.Texture != null)
                return false;
            var source = Snapshot(layer);
            if (i == 2)
            {
                var d = SourceCardinal(yaw) switch
                {
                    RsiDirection.North => 1,
                    RsiDirection.East => 2,
                    RsiDirection.West => 3,
                    _ => 0,
                };
                if (!source.IdentityTransform || source.State != "pipe" || source.Frame != 0 ||
                    state.RsiDirections != RsiDirectionType.Dir4 || state.DelayCount != 1 || source.Color.A != 1 ||
                    !CMU3DSourceReference.Matches(source.Rsi, model.ReferenceRsi) ||
                    !_prototypes.TryIndex<CMU3DModelPrototype>($"CMU3DShipFreezerPipe{d}", out var pipe))
                    return false;
                result.AddRange(ScrubberTurn(pipe.Parts, 0, source.Color));
                key += $":{pipe.ID}:{source.Color}";
                continue;
            }
            if (state.RsiDirections != RsiDirectionType.Dir1 ||
                (i, source.State) is not ((0, "freezerOn" or "freezerOff") or (1, "freezerPanelOpen")) ||
                !CMU3DSpriteAppearance.TryParts(model, source, sprite.Offset, sprite.Scale,
                    (float) sprite.Rotation.Theta, 1, state.DelayCount, false, out var ink, out var frame))
                return false;
            if (i == 0)
                result.AddRange(ink);
            else
                result.AddRange(ink.Where(p => p.Label == "Panel"));
            key += ":" + frame;
        }
        parts = result;
        return result.Count is > 0 and <= 128;
    }
}
