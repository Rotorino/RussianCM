using Content.Server.CMU14.Ship;
using Content.Shared._RMC14.Dropship;
using Content.Shared._RMC14.Xenonids;
using Content.Shared.CMU14.Ship;
using Content.Shared.Gravity;
using Content.Shared.Popups;
using Content.Shared.Shuttles.Components;
using Content.Shared.Shuttles.Systems;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;
using Robust.Shared.Player;
using Robust.Shared.Random;

namespace Content.Server._RMC14.Dropship;

public enum CMUCrashVariant : byte { Normal, Sealed, Catastrophic, Silent }

[RegisterComponent]
public sealed partial class CMUCrashVariantComponent : Component
{
    public CMUCrashVariant Variant;
}

public sealed partial class DropshipSystem
{
    [Dependency] private IRobustRandom _crashRandom = default!;

    private CMUCrashVariant CMUChooseCrash(EntityUid ship, EntityUid user, bool human)
    {
        var variant = !human && HasComp<XenoComponent>(user)
            ? (CMUCrashVariant) _crashRandom.Next(4)
            : CMUCrashVariant.Normal;
        EnsureComp<CMUCrashVariantComponent>(ship).Variant = variant;
        return variant;
    }

    private CMUCrashVariant CMUVariant(EntityUid ship) =>
        CompOrNull<CMUCrashVariantComponent>(ship)?.Variant ?? CMUCrashVariant.Normal;

    // The legacy impact effects use a fixed startup allowance. Use the actual flight
    // clock for the two-minute call, including when a short flight starts inside it.
    public static bool SilentWarningDue(FTLComponent flight, TimeSpan now, float arrivalSeconds)
    {
        var remaining = flight.StateTime.End - now;
        switch (flight.State)
        {
            case FTLState.Starting:
                remaining += TimeSpan.FromSeconds(Math.Max(flight.TravelTime, arrivalSeconds));
                break;
            case FTLState.Travelling:
                remaining += TimeSpan.FromSeconds(arrivalSeconds);
                break;
            case FTLState.Arriving:
                break;
            default:
                return false;
        }

        return remaining <= TimeSpan.FromMinutes(2);
    }

    private void CMUApplyCrash(EntityUid transport, EntityUid map)
    {
        var variant = CMUVariant(transport);
        if (variant == CMUCrashVariant.Normal)
            return;

        var decks = new HashSet<EntityUid>(_zLevels.GetAllNetworkMaps(map)) { map };
        var sealedHull = variant == CMUCrashVariant.Sealed;
        if (variant != CMUCrashVariant.Silent)
        {
            foreach (var deck in decks)
            {
                if (sealedHull)
                    EnsureComp<CMUSealedCrashComponent>(deck);
                else
                {
                    EnsureComp<CMUCatastrophicCrashComponent>(deck);
                    EnsureComp<CMUHullCollapsingMapComponent>(deck);
                }

                var gravity = EnsureComp<GravityComponent>(deck);
                gravity.Enabled = sealedHull;
                gravity.Inherent = sealedHull;
                Dirty(deck, gravity);
                var changed = new GravityChangedEvent(deck, sealedHull);
                RaiseLocalEvent(deck, ref changed, true);
            }
        }

        var message = Loc.GetString(variant switch
        {
            CMUCrashVariant.Sealed => "cmu-crash-sealed",
            CMUCrashVariant.Catastrophic => "cmu-crash-catastrophic",
            _ => "cmu-crash-silent",
        });
        var people = EntityQueryEnumerator<ActorComponent, TransformComponent>();
        while (people.MoveNext(out var player, out _, out var xform))
        {
            if (xform.MapUid is { } level && decks.Contains(level))
                _popup.PopupEntity(message, player, player, PopupType.LargeCaution);
        }

        if (variant != CMUCrashVariant.Catastrophic)
            return;

        // Only tear the main hull on each deck. Shuttles and lifeboats have their own grids.
        var hulls = new Dictionary<EntityUid, (EntityUid Id, MapGridComponent Grid, float Area)>();
        var grids = EntityQueryEnumerator<MapGridComponent, TransformComponent>();
        while (grids.MoveNext(out var uid, out var grid, out var transform))
        {
            if (transform.MapUid is not { } level || !decks.Contains(level) ||
                uid == transport || HasComp<DropshipComponent>(uid))
                continue;
            var area = grid.LocalAABB.Width * grid.LocalAABB.Height;
            if (!hulls.TryGetValue(level, out var previous) || previous.Area < area)
                hulls[level] = (uid, grid, area);
        }
        foreach (var (uid, grid, _) in hulls.Values)
            CMUTearHull(uid, grid);
    }

    private void CMUTearHull(EntityUid uid, MapGridComponent grid)
    {
        var bounds = grid.LocalAABB;
        var wide = bounds.Width > bounds.Height;
        var center = bounds.Center / grid.TileSize;
        var holes = new List<Vector2i>();
        var remove = new List<(Vector2i GridIndices, Tile Tile)>();
        foreach (var tile in _map.GetAllTiles(uid, grid))
        {
            var pos = tile.GridIndices;
            var along = wide ? pos.X - center.X : pos.Y - center.Y;
            var across = wide ? pos.Y - center.Y : pos.X - center.X;
            // A continuous, ragged transverse break, plus secondary decompressions.
            if (Math.Abs(along - 2 * Math.Sin(across / 5)) < _crashRandom.Next(3, 6))
                remove.Add((pos, Tile.Empty));
            else if (_crashRandom.Prob(0.003f))
                holes.Add(pos);
        }
        foreach (var point in holes)
        {
            for (var x = -2; x <= 2; x++)
            for (var y = -2; y <= 2; y++)
            {
                if (x * x + y * y <= 5)
                    remove.Add((point + new Vector2i(x, y), Tile.Empty));
            }
        }
        _map.SetTiles(uid, grid, remove);
    }
}
