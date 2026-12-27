using System.Linq;
using System.Numerics;
using Content.Client.Power.SMES;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TrySmesParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || sprite.NoRotation || !sprite.SnapCardinals || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            sprite.Offset != Vector2.Zero || sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var basis, false) || !basis.Visible ||
            basis.State.Name != "smes" || !Snapshot(basis).IdentityTransform ||
            !Mapped(SmesVisualLayers.Charge, 1, out var charge) || !Mapped(SmesVisualLayers.Input, 2, out var input) ||
            !Mapped(SmesVisualLayers.Output, 3, out var output))
            return false;
        var selected = new List<string>();
        foreach (var layer in sprite.AllLayers)
        {
            if (!layer.Visible)
                continue;
            if (layer is not SpriteComponent.Layer actual || actual.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                actual.Texture != null || actual.Color != Color.White || actual.Offset != Vector2.Zero ||
                actual.Scale != Vector2.One || actual.Rotation != Angle.Zero || actual.CopyToShaderParameters != null ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None ||
                !CMU3DSourceReference.Matches(Snapshot(actual).Rsi, model.ReferenceRsi))
                return false;
            if (actual == basis)
                continue;
            var state = actual.State.Name;
            if (state == null || actual.ShaderPrototype != "unshaded" ||
                !(actual == charge && state is ("smes-og1" or "smes-og2" or "smes-og3" or "smes-og4" or "smes-og5") ||
                  actual == input && state is ("smes-oc0" or "smes-oc1") ||
                  actual == output && state is ("smes-op1" or "smes-op2")) ||
                !model.SpriteStates.ContainsKey(state))
                return false;
            selected.Add(state);
        }
        key = "smes:"+string.Join("+", selected);
        if (selected.SequenceEqual(new[] { "smes-oc0", "smes-op1" }))
        {
            parts = model.Parts;
            return true;
        }
        var assembly = model.Parts.Where(p => p.Label != "smes-oc0" && p.Label != "smes-op1").ToList();
        foreach (var state in selected)
            assembly.AddRange(model.SpriteStates[state].Frames[0].Parts.Where(p => p.Label == state));
        parts = assembly;
        return true;

        bool Mapped(SmesVisualLayers name, int index, out SpriteComponent.Layer? layer)
        {
            layer = null;
            return _sprites.LayerMapTryGet((uid, sprite), name, out var mapped, false) && mapped == index &&
                   _sprites.TryGetLayer((uid, sprite), index, out layer, false);
        }
    }
}
