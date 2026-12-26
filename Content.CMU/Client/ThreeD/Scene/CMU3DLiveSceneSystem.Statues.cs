using System.Numerics;
using Content.Shared.CMU14.ThreeD;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly Dictionary<(EntityUid Parent, Vector2 Source, bool Colossal), CMU3DSceneSurface> _statuePedestals = [];
    private readonly List<(EntityUid Uid, CMU3DModelPrototype Model, Vector2 Source, Vector2 Display)> _pedestalStatues = [];
    private readonly Dictionary<EntityUid,(ushort Original,ushort Seated)> _seatedStoneShadows = [];

    private void CollectStatueContact(EntityUid uid, CMU3DModelPrototype model, Vector2 source, Vector2 display,
        float yaw, IReadOnlyList<CMU3DModelPart>? parts)
    {
        if (model.ID is "CMU3DPlanetHunterStatuePedestal" or "CMU3DPlanetColossalStatuePedestal" &&
            CMU3DScenePlacement.TrySurface(model, uid, display, yaw, out var cap, parts))
            _statuePedestals[(Transform(uid).ParentUid, source, model.ID == "CMU3DPlanetColossalStatuePedestal")] = cap;
        else if (model.ID.StartsWith("CMU3DPlanetCMUHunterShipPlacedCMUYautjaStructureAncientsmallstatue", StringComparison.Ordinal) ||
                 model.ID.StartsWith("CMU3DPlanetColossalWarrior", StringComparison.Ordinal))
            _pedestalStatues.Add((uid, model, source, display));
    }

    private void PlaceStatues()
    {
        _seatedStoneShadows.Clear();
        foreach (var statue in _pedestalStatues)
        {
            var colossal = statue.Model.ID.StartsWith("CMU3DPlanetColossalWarrior", StringComparison.Ordinal);
            if (_statuePedestals.TryGetValue((Transform(statue.Uid).ParentUid, statue.Source, colossal), out var cap) &&
                StatueSeat(statue.Model, statue.Display - cap.Position, cap, out var offset))
            {
                _surfaceOffsets[statue.Uid] = offset;
                if (colossal && statue.Model.Parts.Count > 0 &&
                    statue.Model.Parts[^1] is { Label: "Original cast shadow", Surface: { } original } &&
                    _prototypes.TryIndex<CMU3DSurfacePrototype>(statue.Model.ID+"SeatedShadow", out var seated))
                    _seatedStoneShadows[statue.Uid] = (_prototypes.Index(original).AtlasIndex,seated.AtlasIndex);
            }
        }
    }

    private static bool StatueSeat(CMU3DModelPrototype model, Vector2 delta, CMU3DSceneSurface cap,
        out Vector3 offset)
    {
        offset = Vector3.Zero;
        var min = new Vector2(float.PositiveInfinity);
        var max = new Vector2(float.NegativeInfinity);
        foreach (var part in model.Parts)
        {
            if (part.Label != "Carved stone" || part.Min.Z != 0)
                continue;
            min = Vector2.Min(min, new Vector2(part.Min.X, part.Min.Y));
            max = Vector2.Max(max, new Vector2(part.Max.X, part.Max.Y));
        }
        var lower = new Vector2(cap.Min.X, cap.Min.Y) - min;
        var upper = new Vector2(cap.Max.X, cap.Max.Y) - max;
        if (!float.IsFinite(min.X) || lower.X > upper.X || lower.Y > upper.Y)
            return false;
        // Restore the last source row to the cap, then keep both feet inside its edges.
        var frameHalfHeight = model.ID.StartsWith("CMU3DPlanetColossalWarrior", StringComparison.Ordinal) ? 1.75f : .5f;
        var preferred = delta + model.SourceSpriteOffset - model.GroundOffset - new Vector2(0, frameHalfHeight + cap.Max.Z);
        offset = new Vector3(Vector2.Clamp(preferred, lower, upper) - delta, cap.Max.Z + .002f);
        return true;
    }
}
