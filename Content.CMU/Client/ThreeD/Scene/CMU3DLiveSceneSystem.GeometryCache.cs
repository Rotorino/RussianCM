using System.Numerics;
using Content.Shared.CMU14.ThreeD;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly record struct GeometryKey(IReadOnlyList<CMU3DModelPart> Parts, float Yaw, float HeightScale,
        float WallHeight, Color Tint, bool ReceivesWallStains, bool ReceivesRemains, byte? GlowThreshold, bool ReceivesBoardCover);
    private readonly record struct Geometry(GeometryKey Key, List<CMU3DSceneBox>? Boxes, int PartCount);
    private readonly Dictionary<EntityUid, Geometry> _geometryCache = [];
    private readonly HashSet<EntityUid> _geometryUsed = [];
    private readonly List<EntityUid> _geometryStale = [];
    private int _cachedParts;
    private readonly HashSet<EntityUid> _publishedSources = [];
    private readonly Dictionary<EntityUid, int> _mapDemand = [];
    private int _mapRejectedParts;
    private readonly HashSet<EntityUid> _nearSources = [];
    private readonly HashSet<EntityUid> _nextNearSources = [];
    private readonly HashSet<EntityUid> _detailedWalls = [];
    private readonly HashSet<EntityUid> _nextDetailedWalls = [];
    private readonly Dictionary<IReadOnlyList<CMU3DModelPart>, IReadOnlyList<CMU3DModelPart>> _distantWalls = [];

    private bool NearSource(EntityUid uid, Vector2 position, Vector2 origin) =>
        Vector2.DistanceSquared(position, origin) <= (_nearSources.Contains(uid) ? 100 : 64);

    // CMU14 - cache the four selected RSI corners alongside the one-box distant assembly.
    private sealed class GeologicalShell(ushort[] corners, Color tint) : List<CMU3DModelPart>(1)
    {
        public readonly CMU3DSceneBox.Crown Crown = new(corners, tint);
    }

    private IReadOnlyList<CMU3DModelPart> WallDetail(EntityUid uid, IReadOnlyList<CMU3DModelPart> parts,
        Vector2 position, float height)
    {
        if (position.LengthSquared() + height * height <= (_detailedWalls.Contains(uid) ? 64 : 36))
        {
            _nextDetailedWalls.Add(uid);
            return parts;
        }
        if (!_distantWalls.TryGetValue(parts, out var distant))
        {
            distant = CMU3DSceneDetail.DistantWall(parts);
            if (distant.Count == 1 && distant[0].Label == "distant geological shell" &&
                parts.Count == 9 && parts[0].Max.Y is 0f or .3125f &&
                parts[0].Surface is { } se && parts[1].Surface is { } ne &&
                parts[2].Surface is { } nw && parts[3].Surface is { } sw)
            {
                // Order each row west to east. The last entry is the southern band's pixel height.
                distant = new GeologicalShell([_prototypes.Index(sw).AtlasIndex, _prototypes.Index(se).AtlasIndex,
                    _prototypes.Index(nw).AtlasIndex, _prototypes.Index(ne).AtlasIndex,
                    (ushort) ((parts[0].Max.Y + .5f) * 32)], parts[5].Color) { distant[0] };
            }
            _distantWalls[parts] = distant;
        }
        return distant;
    }

    private void ClearGeometryCache()
    {
        CancelRefresh();
        _geometryCache.Clear();
        _geometryUsed.Clear();
        _geometryStale.Clear();
        _terrainBounds.Clear();
        _cachedParts = 0;
        _combined.Clear();
        _publishedSources.Clear();
        _mapDemand.Clear();
        _nearSources.Clear();
        _nextNearSources.Clear();
        _detailedWalls.Clear();
        _nextDetailedWalls.Clear();
        _distantWalls.Clear();
        _activeAnimatedSprites.Clear();
        _publishedEmptyMounts.Clear();
        _pendingEmptyMounts.Clear();
    }

    private void PruneGeometryCache()
    {
        _geometryStale.Clear();
        foreach (var uid in _geometryCache.Keys)
            if (!_geometryUsed.Contains(uid)) _geometryStale.Add(uid);
        foreach (var uid in _geometryStale)
        {
            _cachedParts -= _geometryCache[uid].Boxes?.Count ?? 0;
            _geometryCache.Remove(uid);
        }
    }

    private void AppendGeometry(IReadOnlyList<CMU3DSceneBox> boxes, Vector2 position)
    {
        var offset = new Vector3(position, 0);
        for (var i = 0; i < boxes.Count; i++)
            _entityBoxes.Add(boxes[i] with { Center = boxes[i].Center + offset });
    }
}
