using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryPocketPack(SpriteComponent sprite, CMU3DModelPrototype model, bool translated,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var owner = model.ReferencePrototype;
        if (owner == null || MetaData(sprite.Owner).EntityPrototype?.ID != owner ||
            !sprite.Visible || sprite.EnableDirectionOverride || sprite.Color != Color.White)
            return false;

        var cans = owner == "RMCBeerPack" && model.ID == "CMU3DMapDrinkStockRMCBeerPack";
        var tube = owner == "RMCTarbackTube";
        var box = owner == "RMCMatchboxFull";
        var book = model.ReferenceState == "mpacket";
        var count = tube || box ? 2 : model.SpriteStates.Count;
        var index = 0;
        var previous = -1;
        SpriteComponent.Layer? selected = null;
        foreach (var candidate in sprite.AllLayers)
        {
            var i = index++;
            if (!candidate.Visible)
                continue;
            if (candidate is not SpriteComponent.Layer layer)
                return false;
            // GenericVisualizer reserves a blank closeLayer because the printed
            // base has no map key. It contributes no texture to the live sprite.
            if (i >= count && !layer.State.IsValid && layer.Texture == null)
                continue;
            var face = ChargerSnapshot(layer);
            if (i >= count || !face.IdentityTransform || face.Unshaded || face.Color != Color.White ||
                face.Frame != 0 || face.FrameCount != 1 || face.State == null ||
                !CMU3DSourceReference.Matches(face.Rsi, model.ReferenceRsi))
                return false;

            if (tube)
            {
                // The open and empty keys share layer zero. The filled shell
                // is layer one and must never be displayed simultaneously.
                if (selected != null || face.State != (i == 0 ? "tarbacktube_empty" : "tarbacktube"))
                    return false;
            }
            else
            {
                // ItemCounter shows a consecutive prefix. A missing intermediate
                // layer cannot be represented by the precomposed count pose.
                if (i != previous + 1)
                    return false;
                if (cans)
                {
                    if (face.State != $"6-pack-{i+1}")
                        return false;
                }
                else if (i == 0)
                {
                    if (face.State != model.ReferenceState)
                        return false;
                }
                else if (model.ID == "CMU3DMapEngineeringStockRMCEngineerKit")
                {
                    if (i != 1 || face.State != "toolkit_empty" ||
                        !_sprites.LayerMapTryGet((sprite.Owner, sprite), "openLayer", out var slot, false) || slot != i)
                        return false;
                }
                else if (box)
                {
                    if (!face.State.StartsWith("matchbox-", StringComparison.Ordinal))
                        return false;
                }
                else if (face.State != (book ? $"mpacket{i-1}" : i == 1 ? "open" : $"cig{i-1}"))
                    return false;
            }
            previous = i;
            selected = layer;
        }

        return selected != null && CMU3DSpriteAppearance.TryParts(model, Snapshot(selected),
            translated ? model.SourceSpriteOffset : sprite.Offset, sprite.Scale, (float)sprite.Rotation.Theta,
            1, 1, false, out parts, out key);
    }
}
