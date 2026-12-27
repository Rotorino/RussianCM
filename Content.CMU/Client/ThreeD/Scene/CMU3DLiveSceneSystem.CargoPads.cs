using System.Numerics;
using Content.Client.IconSmoothing;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Client.Utility;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private const string CargoPadPrefix = "CMU3DMapCargoPad";

    private bool TryCargoPad(CMU3DSceneCatalog catalog, EntityUid uid, SpriteComponent sprite,
        CMU3DModelPrototype model, out IReadOnlyList<CMU3DModelPart> parts, out string key, out float yaw)
    {
        parts = [];
        key = string.Empty;
        yaw = 0;
        var mode = model.ReferencePrototype == "CargoPalletBuy" ? "Buy" : "Sell";
        var prefix = mode == "Buy" ? "cargo_pallet_buy_" : "cargo_pallet_sell_";
        if (!Transform(uid).Anchored || !TryComp<IconSmoothComponent>(uid, out var smooth) ||
            !smooth.Enabled || smooth.Mode != IconSmoothingMode.Corners || smooth.StateBase != prefix ||
            !sprite.Visible || sprite.Offset != Vector2.Zero || sprite.Scale != Vector2.One ||
            sprite.Rotation != Angle.Zero || sprite.NoRotation || sprite.SnapCardinals ||
            sprite.EnableDirectionOverride || sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0)
            return false;
        var rotation = _transform.GetWorldRotation(uid);
        var direction = SourceCardinal(rotation);
        yaw = ResidualSpriteYaw(rotation, direction);
        var turn = direction switch { RsiDirection.East => 1, RsiDirection.North => 2, RsiDirection.West => 3, _ => 0 };
        var preview = false;
        var seen = 0;
        var geometry = new List<CMU3DModelPart>();
        key = model.ID + ":" + turn;
        foreach (var entry in sprite.AllLayers)
        {
            if (!entry.Visible || entry.Color.A == 0 || !entry.RsiState.IsValid && entry.Texture == null)
                continue;
            if (entry is not SpriteComponent.Layer layer || layer.ActualState is not { DelayCount: 1 } state ||
                layer.Color != Color.White || !Snapshot(layer).IdentityTransform || layer.Texture != null ||
                layer.CopyToShaderParameters != null || layer.Shader != null)
                return false;
            var path = layer.ActualRsi?.Path.ToString();
            var name = layer.State.Name;
            if (!preview)
            {
                if (name != "catwalk_preview" || !CMU3DSourceReference.Matches(path, "Structures/catwalk.rsi") ||
                    layer.DirOffset != SpriteComponent.DirectionOffset.None || state.RsiDirections != RsiDirectionType.Dir1)
                    return false;
                for (var q = 0; q < 4; q++)
                {
                    if (catalog.PalletSection($"{CargoPadPrefix}Mesh{turn}Q{q}") is not { } mesh)
                        return false;
                    geometry.AddRange(mesh.Parts);
                }
                preview = true;
                continue;
            }
            if (state.RsiDirections != RsiDirectionType.Dir4 || !CMU3DSourceReference.Matches(path, model.ReferenceRsi) ||
                name == null || name.Length != prefix.Length + 1 || !name.StartsWith(prefix, StringComparison.Ordinal) ||
                name[^1] is < '0' or > '7')
                return false;
            var quadrant = direction.OffsetRsiDir(layer.DirOffset) switch
            {
                RsiDirection.South => 0, RsiDirection.East => 1,
                RsiDirection.North => 2, RsiDirection.West => 3, _ => -1
            };
            if (quadrant < 0 || (seen & (1 << quadrant)) != 0 ||
                catalog.PalletSection($"{CargoPadPrefix}{mode}{name[^1]}Q{quadrant}") is not { } plate)
                return false;
            seen |= 1 << quadrant;
            geometry.AddRange(plate.Parts);
            key += $":{quadrant}{name[^1]}";
        }
        parts = geometry;
        return preview && seen == 15;
    }

    private void SupportFreight(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var (uid, cargo) in _hatSites)
        {
            if (cargo.Model is not ("CMU3DMapStorageCrateConstruction" or "CMU3DMapBodyBag"))
                continue;
            offsets.TryGetValue(uid, out var shift);
            if (MathF.Abs(shift.Z) >= .001f)
                continue;
            foreach (var (peer, pad) in _hatSites)
            {
                if (!pad.Exact || !pad.Model.StartsWith(CargoPadPrefix, StringComparison.Ordinal) ||
                    Transform(uid).ParentUid != Transform(peer).ParentUid)
                    continue;
                var delta = cargo.Pivot - pad.Pivot;
                if (MathF.Max(MathF.Abs(delta.X), MathF.Abs(delta.Y)) >= .5f)
                    continue;
                offsets[uid] = new(shift.X, shift.Y, .0185f);
                break;
            }
        }
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DModelPrototype? PalletSection(string id) => _models.GetValueOrDefault(id);
}
