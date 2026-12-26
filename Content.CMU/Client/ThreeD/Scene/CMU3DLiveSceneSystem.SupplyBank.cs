using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    // Six independent storage networks occupy a single stock sprite footprint on Bush.
    // Keep the complete case only when all six have already been admitted at the same pose.
    private void ShareSupplyBank()
    {
        foreach (var owner in _ordered)
        {
            if (owner.Meta.EntityPrototype?.ID != "RMCChemStorageGroundWeYu" || TerminatingOrDeleted(owner.Uid) ||
                !_prototypes.TryIndex<CMU3DModelPrototype>("CMU3DShipSupplyBankSouth", out var model) ||
                !TrySpriteParts(owner.Sprite, model, out var parts, out _) ||
                _boxes.Count(b => b.Source == owner.Uid) != parts.Count)
                continue;
            var anchor = Transform(owner.Uid);
            if (anchor.LocalRotation != Angle.Zero)
                continue;
            var ids = new HashSet<EntityUid>();
            var networks = new HashSet<string>();
            foreach (var row in _ordered)
            {
                if (row.Meta.EntityPrototype?.ID is not { } id ||
                    id is not ("RMCChemStorageDrinks" or "RMCChemStorageMedbay" or "RMCChemStorageOCP" or
                        "RMCChemStorageResearch" or "RMCChemStorageGround" or "RMCChemStorageGroundWeYu") ||
                    TerminatingOrDeleted(row.Uid))
                    continue;
                var tr = Transform(row.Uid);
                if (tr.ParentUid != anchor.ParentUid || tr.LocalPosition != anchor.LocalPosition ||
                    tr.LocalRotation != anchor.LocalRotation)
                    continue;
                var sprite = row.Sprite;
                if (!sprite.Visible || sprite.NoRotation || sprite.SnapCardinals || sprite.EnableDirectionOverride ||
                    sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
                    sprite.Color != Color.White || sprite.Offset != new Vector2(.5f, 0) ||
                    sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero ||
                    sprite.AllLayers.Count() != 1 || sprite.AllLayers.First() is not SpriteComponent.Layer layer ||
                    !layer.Visible || layer.Color != Color.White || layer.State.Name != "chemstorage" ||
                    layer.CopyToShaderParameters != null || layer.DirOffset != SpriteComponent.DirectionOffset.None ||
                    !Snapshot(layer).IdentityTransform ||
                    !CMU3DSourceReference.Matches(Snapshot(layer).Rsi, model.ReferenceRsi) ||
                    !_boxes.Any(b => b.Source == row.Uid) || !networks.Add(id))
                {
                    ids.Clear();
                    break;
                }
                ids.Add(row.Uid);
            }
            if (ids.Count == 6 && ids.Remove(owner.Uid))
                _boxes.RemoveAll(b => b.Source is { } source && ids.Contains(source));
        }
    }
}
