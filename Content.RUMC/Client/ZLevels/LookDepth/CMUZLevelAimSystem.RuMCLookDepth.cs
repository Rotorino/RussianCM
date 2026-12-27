using Content.Shared._RuMC14.ZLevels.LookDepth;
using Content.Shared.CMU14.ZLevels.Core.Components;
using Robust.Shared.Map;

namespace Content.Client.CMU14.ZLevels.Core;

public sealed partial class CMUZLevelAimSystem
{
    [Dependency] private RuMCZLevelLookDepthSystem _lookDepth = default!;

    // looking up never aims down, so the per-frame check can skip the level search
    private bool IsLookingUp(EntityUid user)
    {
        return TryComp<CMUZLevelViewerComponent>(user, out var viewer) && viewer.LookUp;
    }

    /// <summary>
    /// Aims at the highest level showing a target or floor under the cursor.
    /// </summary>
    private int ResolveLookUpAim(EntityUid user, EntityUid map, MapCoordinates cursor, out MapCoordinates aim)
    {
        aim = cursor;

        // same levels the viewport draws
        var depth = Math.Clamp(_lookDepth.GetLookUpDepth(user), 1, Math.Max(1, CMUZRenderSettings.Depth(_config)));
        var eye = _transform.GetWorldPosition(_vehicleView.GetViewSource(user));
        depth = _zLevels.GetOpenUpperShotViewDepth(map, eye, depth);

        // floors on the way are checked by the server along the shot line
        for (var level = depth; level >= 1; level--)
        {
            if (!TryAimAtLevel(user, map, level, cursor, out var candidate, out var hit))
                continue;

            if (hit || level == 1)
            {
                aim = candidate;
                return level;
            }

            // open air shows the level below
            if (!_zLevels.TryMapOffset(map, level, out var levelEnt, out var levelMap) ||
                _zLevels.IsZShotPathOpen(levelEnt.Value.Owner, candidate.Position, candidate.Position))
            {
                continue;
            }

            // a shot past one level is aimed in that level's map
            aim = new MapCoordinates(candidate.Position, levelMap.MapId);
            return level;
        }

        return 0;
    }
}
