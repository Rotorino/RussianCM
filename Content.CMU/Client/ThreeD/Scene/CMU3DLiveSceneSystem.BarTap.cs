using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private IReadOnlyList<CMU3DModelPart> FitBarTap(EntityUid uid, Vector2 anchor, float yaw,
        IReadOnlyList<CMU3DModelPart> parts)
    {
        var parent = Transform(uid).ParentUid;
        foreach (var peer in _ordered)
        {
            if (TerminatingOrDeleted(peer.Uid) || !peer.Sprite.Visible || peer.Position != anchor || Transform(peer.Uid).ParentUid != parent ||
                MathF.Sin(peer.Yaw - yaw) <= .99999f || peer.Meta.EntityPrototype is not { } proto ||
                _catalog?.Resolve(proto.ID) is not { Exact: true, Model.ID: "CMU3DWallAPC" })
                continue;
            // Keep the .40625 right edge .002 short of the controller at .305.
            var shift = new Vector3(-.10325f, 0, 0);
            var moved = new CMU3DModelPart[parts.Count];
            for (var i = 0; i < parts.Count; i++)
            {
                var p = parts[i];
                moved[i] = new CMU3DModelPart { Label = p.Label, Min = p.Min + shift, Max = p.Max + shift, Color = p.Color };
            }
            return moved;
        }
        return parts;
    }

    private bool TryBarTap(CMU3DSceneCatalog catalog, SpriteComponent sprite,
        CMU3DModelPrototype model, out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || sprite.EnableDirectionOverride || sprite.SnapCardinals ||
            !TrySpriteParts(sprite, model, out var first, out key))
            return false;

        var result = new List<CMU3DModelPart>(first);
        for (var i = 1; i < 3; i++)
        {
            if (catalog.BarTapSection(model.ID[..^1] + i) is not { } section ||
                section.ReferencePrototype != model.ReferencePrototype || section.ReferenceDirection != model.ReferenceDirection ||
                section.ReferenceRsi != model.ReferenceRsi || section.ReferenceState != model.ReferenceState ||
                !TrySpriteParts(sprite, section, out var next, out var pose) || pose != key)
                return false;
            result.AddRange(next);
        }
        parts = result;
        return true;
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DModelPrototype? BarTapSection(string id) => _models.GetValueOrDefault(id);
}
