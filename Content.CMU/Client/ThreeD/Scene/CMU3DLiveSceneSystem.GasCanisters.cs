using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryCanisterParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || !sprite.NoRotation || sprite.SnapCardinals || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var basis, false) || !basis.Visible ||
            basis.State.Name != model.ReferenceState || !Snapshot(basis).IdentityTransform)
            return false;
        if (model.ID == "CMU3DMapGasCanisterLiquidOxygen")
            return TryLiquidOxygenLayers(uid, sprite, model, out parts, out key);
        var vessel = model.ID.StartsWith("CMU3DMapPressureVessel", StringComparison.Ordinal);
        SpriteComponent.Layer? lockLayer = null;
        if (vessel && _sprites.LayerMapTryGet((uid, sprite), "locked", out var lockSlot, false))
            _sprites.TryGetLayer((uid, sprite), lockSlot, out lockLayer, false);
        SpriteComponent.Layer? pressure = null;
        var hasPressure = _sprites.LayerMapTryGet((uid, sprite), "pressureLight", out var pressureSlot, false);
        if (hasPressure)
            _sprites.TryGetLayer((uid, sprite), pressureSlot, out pressure, false);
        var hasTank = _sprites.LayerMapTryGet((uid, sprite), "tankInserted", out var tankSlot, false);
        var hasPort = _sprites.LayerMapTryGet((uid, sprite), "connectedToPort", out var portSlot, false);
        SpriteComponent.Layer? tank = null;
        SpriteComponent.Layer? port = null;
        if (hasTank)
            _sprites.TryGetLayer((uid, sprite), tankSlot, out tank, false);
        if (hasPort)
            _sprites.TryGetLayer((uid, sprite), portSlot, out port, false);
        var tankVisible = false;
        var portVisible = false;
        foreach (var layer in sprite.AllLayers)
        {
            if (!layer.Visible)
                continue;
            if (layer is not SpriteComponent.Layer actual ||
                actual.Scale != Vector2.One || actual.Offset != Vector2.Zero || actual.Rotation != Angle.Zero ||
                actual.Texture != null || actual.Color != Color.White || actual.CopyToShaderParameters != null ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None ||
                actual.ActualState?.RsiDirections != RsiDirectionType.Dir1 ||
                !CMU3DSourceReference.Matches(Snapshot(actual).Rsi, model.ReferenceRsi))
                return false;
            if (actual == basis)
                continue;
            if (actual == lockLayer && actual.ShaderPrototype == "unshaded" && actual.State.Name is ("locked" or "unlocked"))
                continue;
            if (actual == pressure)
            {
                if (actual.State.Name is not ("can-o0" or "can-o1" or "can-o2" or "can-o3") ||
                    actual.ShaderPrototype != "unshaded")
                    return false;
                continue;
            }
            if (actual.Shader != null || actual.ShaderPrototype != null || actual.ActualState?.DelayCount != 1)
                return false;
            if (actual == tank && actual.State.Name == "can-open")
                tankVisible = true;
            else if (actual == port && actual.State.Name == "can-connector")
                portVisible = true;
            else
                return false;
        }
        var selected = pressure is { Visible: true } ? pressure : basis;
        if (!CMU3DSpriteAppearance.TryParts(model, Snapshot(selected) with { IdentityTransform = true },
            sprite.Offset, sprite.Scale, (float) sprite.Rotation.Theta, 1, selected.ActualState!.DelayCount,
            false, out parts, out key))
            return false;
        if (vessel)
        {
            // The saved pressure poses include the normal lock color. On a client
            // the independently mapped lock layer can change or disappear at any time.
            if (portVisible || tankVisible)
                return false;
            var resolved = new List<CMU3DModelPart>(parts);
            resolved.RemoveAll(p => p.Label is "locked" or "unlocked");
            if (lockLayer is { Visible: true })
            {
                var lockState = lockLayer.State.Name;
                if (lockState is not ("locked" or "unlocked") ||
                    !AddCanisterAccessory(resolved, model, lockState, false))
                    return false;
                key += ":" + lockState;
            }
            parts = resolved;
            return true;
        }
        if (!tankVisible && !portVisible)
            return true;
        var assembly = new List<CMU3DModelPart>(parts);
        if (portVisible)
        {
            if (!AddCanisterAccessory(assembly, model, "can-connector", false))
                return false;
            key += ":port";
        }
        if (tankVisible)
        {
            var aboveLight = selected == pressure && tankSlot > pressureSlot;
            if (!AddCanisterAccessory(assembly, model, "can-open", aboveLight))
                return false;
            key += aboveLight ? ":tank-front" : ":tank";
            if (!aboveLight && selected == pressure && selected.State.Name == "can-o0")
            {
                if (model.InsertedTankIndicator is not { } indicator || !_prototypes.TryIndex(indicator, out var pulse) ||
                    !pulse.SpriteStates.TryGetValue("can-o0", out var state) || selected.AnimationFrame >= state.Frames.Count)
                    return false;
                assembly.AddRange(state.Frames[selected.AnimationFrame].Parts);
            }
        }
        parts = assembly;
        return true;
    }

    private static bool AddCanisterAccessory(List<CMU3DModelPart> parts, CMU3DModelPrototype model,
        string state, bool aboveLight)
    {
        if (!model.SpriteStates.TryGetValue(state, out var pose) || pose.Frames.Count != 1)
            return false;
        var previous = parts.Count;
        foreach (var part in pose.Frames[0].Parts)
        {
            if (part.Label != state)
                continue;
            var offset = new Vector3(0, -.008f, 0);
            parts.Add(aboveLight ? new CMU3DModelPart { Label=part.Label, Min=part.Min+offset, Max=part.Max+offset,
                Color=part.Color, Surface=part.Surface, SurfaceAxis=part.SurfaceAxis } : part);
        }
        return parts.Count > previous;
    }
}
