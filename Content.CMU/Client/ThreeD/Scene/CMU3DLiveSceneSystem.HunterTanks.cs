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
    internal bool TryHunterTank(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var highCapacity = model.ID == "CMU3DShipWaterCart";
        if (!HasComp<SolutionContainerVisualsComponent>(uid) || !sprite.NoRotation || sprite.GranularLayersRendering ||
            (highCapacity ? sprite.EnableDirectionOverride : !sprite.EnableDirectionOverride || sprite.DirectionOverride != Direction.South) ||
            sprite.SnapCardinals || sprite.Color != Color.White || _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.LayerMapTryGet((uid, sprite), SolutionContainerLayers.Fill, out var fillIndex, false) ||
            fillIndex != 1)
            return false;

        var layers = sprite.AllLayers.ToArray();
        if (layers.Length != 2 || layers[0] is not SpriteComponent.Layer face ||
            layers[1] is not SpriteComponent.Layer gauge ||
            face.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
            face.CopyToShaderParameters != null ||
            !CMU3DSpriteAppearance.TryParts(model, Snapshot(face), sprite.Offset, sprite.Scale,
                (float)sprite.Rotation.Theta, 1, 1, false, out var full, out key))
            return false;

        var body = full.Where(p => p.Label != "fill").ToList();
        if (gauge.Visible)
        {
            var sample = Snapshot(gauge);
            var water = model.ReferenceState == "watertank";
            if (gauge.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                gauge.CopyToShaderParameters != null || !sample.IdentityTransform || sample.Frame != 0 ||
                sample.State == null || sample.Rsi == null || !CMU3DReagentTankAppearance.ValidColor(gauge.Color) ||
                !_prototypes.TryIndex<CMU3DModelPrototype>(highCapacity ? "CMU3DShipWaterGauge" :
                    water ? "CMU3DHunterLevelWater" : "CMU3DHunterLevelFuel", out var levels) ||
                !CMU3DSourceReference.Matches(sample.Rsi, levels.ReferenceRsi) ||
                !levels.SpriteStates.TryGetValue(sample.State, out var pose))
                return false;
            var lift = model.ID.EndsWith("RaisedDeck", StringComparison.Ordinal) ? Vector3.UnitZ * .054f : Vector3.Zero;
            foreach (var p in pose.Frames[0].Parts)
            {
                body.Add(new CMU3DModelPart
                {
                    Label = p.Label, Min = p.Min + lift, Max = p.Max + lift, Shape = p.Shape,
                    Color = gauge.Color, Surface = p.Surface, SurfaceAxis = p.SurfaceAxis
                });
            }
        }
        key += $":{gauge.Visible}:{gauge.State.Name}:{gauge.Color.ToHex()}";
        parts = body;
        return body.Count is > 0 and <= 128;
    }
}
