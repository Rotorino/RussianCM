using System;
using System.Collections.Generic;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.GameObjects;
using Robust.Shared.Maths;

namespace Content.Client.CMU14.ThreeD.Scene;

internal static class CMU3DHydroTray
{
    private static readonly string[] Alerts =
        ["over_harvest3", "over_lowhealth3", "over_alert3", "over_lownutri3", "over_lowwater3"];

    private static readonly int[][] Frames =
    [
        [36833, 36834, 36835, 36836, 36836, 36837, 36838],
        [36839, 36840, 36841, 36842, 36842, 36843, 36844],
        [36845, 36846, 36847, 36848, 36848, 36849, 36850],
        [36851, 36852, 36853, 36854, 36855, 36856, 36856],
        [36857, 36858, 36859, 36860, 36861, 36862, 36863],
    ];

    private static readonly string[] PortableAlerts =
        ["harvest3", "lowhealth3", "alert3", "lownutri3", "lowwater3"];

    private static readonly int[][] PortableFrames =
    [
        [26749, 26750, 26751, 26752, 26752, 26753, 26754],
        [26755, 26756, 26757, 26758, 26758, 26759, 26760],
        [26761, 26762, 26763, 26764, 26764, 26765, 26766],
        [26767, 26768, 26769, 26770, 26771, 26772, 26772],
        [26773, 26774, 26775, 26776, 26777, 26778, 26779],
    ];

    internal static bool IsTray(string id) => id is "CMU3DHydroponicsTray" or "CMU3DPlanetPortableTray";

    internal static bool TryParts(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart>? parts, out string key)
    {
        parts = null;
        key = string.Empty;
        var portable = model.ID == "CMU3DPlanetPortableTray";
        var alerts = portable ? PortableAlerts : Alerts;
        var frames = portable ? PortableFrames : Frames;
        var prefix = portable ? "CMU3DPlanetPortableTraySurface" : "CMU3DPlanetHydroTraySurface";
        var found = false;
        var seen = 0;
        List<CMU3DModelPart>? pose = null;
        foreach (var item in sprite.AllLayers)
        {
            if (!item.Visible)
                continue;
            var rsi = portable
                ? (found ? "/Structures/Hydroponics/overlays.rsi" : "/Structures/Hydroponics/containers.rsi")
                : "/_RMC14/Structures/hydroponics.rsi";
            if (item is not SpriteComponent.Layer layer ||
                item.ActualRsi?.Path.ToString().EndsWith(rsi, StringComparison.Ordinal) != true ||
                layer.Offset != Vector2.Zero || layer.Scale != Vector2.One || layer.Rotation != Angle.Zero ||
                layer.Color != Color.White || layer.Shader != null || layer.ActualState == null)
                return false;
            if (!found && layer.State.Name == "hydrotray3")
            {
                found = true;
                continue;
            }
            var i = Array.IndexOf(alerts, layer.State.Name);
            var frame = layer.AnimationFrame;
            if (!found || i < 0 || (seen & (1 << i)) != 0 || (uint)frame >= frames[i].Length ||
                layer.ActualState.DelayCount != frames[i].Length)
                return false;
            seen |= 1 << i;
            pose ??= new List<CMU3DModelPart>(model.Parts);
            var left = (4 + 5 * i - 16) / 32f;
            var slot = frames[i][frame];
            pose.Add(new CMU3DModelPart
            {
                Label = alerts[i],
                Min = new Vector3(left, -14 / 32f, .384f),
                Max = new Vector3(left + 4 / 32f, -11 / 32f, .387f),
                Surface = $"{prefix}{slot}",
                SurfaceAxis = CMU3DSurfaceAxis.XY,
            });
            key += "/" + slot;
        }
        parts = pose;
        return found;
    }
}
