using System.Linq;
using System.Numerics;
using Content.Client.Wires.Visualizers;
using Content.Shared.APC;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryStockApc(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var uid = sprite.Owner;
        if (!sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
            MetaData(uid).EntityPrototype?.ID is not ("BaseAPC" or "APCBasic" or "APCHyperCapacity") ||
            !_sprites.LayerMapTryGet((uid, sprite), WiresVisualLayers.MaintenancePanel, out var panel, false) || panel != 1 ||
            !_sprites.LayerMapTryGet((uid, sprite), ApcVisualLayers.ChargeState, out var display, false) || display != 2 ||
            !_sprites.LayerMapTryGet((uid, sprite), ApcVisualLayers.Equipment, out var channel, false) || channel != 3)
            return false;

        var result = new List<CMU3DModelPart>();
        var index = 0;
        foreach (var layer in sprite.AllLayers)
        {
            var slot = index++;
            // Off is a visible Equipment layer with a null state in ApcVisualizerSystem.
            if (!layer.Visible || !layer.RsiState.IsValid && layer.Texture == null)
            {
                if (slot == 0 || slot == display)
                    return false;
                continue;
            }
            if (slot > channel || layer is not SpriteComponent.Layer actual ||
                actual.ActualState is not { RsiDirections: RsiDirectionType.Dir4 } rsi ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None || actual.CopyToShaderParameters != null ||
                actual.Offset != Vector2.Zero || actual.Scale != Vector2.One || actual.Texture != null ||
                actual.Rotation != Angle.Zero)
                return false;

            var face = Snapshot(actual);
            if (slot >= display)
            {
                if (actual.ShaderPrototype != "unshaded")
                    return false;
                face = face with { IdentityTransform = true };
            }
            var valid = slot switch
            {
                0 => face.State == "base",
                1 => face.State == "panel",
                2 => face.State is "display-full" or "display-lack" or "display-charging" or "display-remote" or
                    "display-tripped" or "emag-unlit",
                3 => face.State is "channel-on" or "channel-disconnected" or "channel-tripped",
                _ => false,
            };
            if (!valid || !CMU3DSpriteAppearance.TryParts(model, face, sprite.Offset, sprite.Scale,
                    (float) sprite.Rotation.Theta, 4, rsi.DelayCount, false, out var frame, out var clock))
                return false;
            // Standalone poses include the case. Keep one copy and use each live
            // layer's frame independently, including the empty blink frames.
            if (slot > 0)
                key += "|";
            key += clock;
            var start = slot == 0 ? 0 : model.Parts.Count;
            if (frame.Count < start)
                return false;
            for (var i = start; i < frame.Count; i++)
                result.Add(frame[i]);
        }
        if (index <= channel || result.Count is < 1 or > 128)
            return false;
        parts = result;
        return true;
    }

    private static CMU3DModelPart[] LooseStockApc(CMU3DModelPrototype model,
        IReadOnlyList<CMU3DModelPart> parts)
    {
        var center = 1.85f + (model.ReferenceDirection switch { 0 => 0, 1 => 6, _ => 4 }) / 32f;
        var flat = parts.Select(p => new CMU3DModelPart
        {
            Min = new Vector3(p.Min.X, p.Min.Z - center, -.353f - p.Max.Y),
            Max = new Vector3(p.Max.X, p.Max.Z - center, -.353f - p.Min.Y),
            Color = p.Color, Shape = p.Shape, Surface = p.Surface, Label = p.Label,
            SurfaceAxis = CMU3DSurfaceAxis.XY, Unshaded = p.Unshaded,
        }).ToList();
        var left = model.Parts.Min(p => p.Min.X) + .032f;
        var right = model.Parts.Max(p => p.Max.X) - .052f;
        var near = model.Parts.Min(p => p.Min.Z) - center + .025f;
        var far = model.Parts.Max(p => p.Max.Z) - center - .025f;
        foreach (var x in new[] { left, right })
        {
            flat.Add(new CMU3DModelPart
            {
                Label = "Controller foot", Color = model.Parts[0].Color,
                Min = new Vector3(x, near, 0), Max = new Vector3(x + .02f, far, .125f),
            });
        }
        return flat.ToArray();
    }
}
