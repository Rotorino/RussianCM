using System.Numerics;
using Content.Server.Spawners.Components;
using Content.Shared._RMC14.Areas;
using Content.Shared._RMC14.Atmos;
using Content.Shared._RMC14.Spawners;
using Content.Shared.Buckle;
using Content.Shared.Buckle.Components;
using Content.Shared.Chasm;
using Content.Shared.CMU14.CharonsCrucible;
using Content.Shared.CMU14.Chasm;
using Content.Shared.CMU14.Round.GunGame;
using Content.Shared.CMU14.Threats;
using Content.Shared.Examine;
using Content.Shared.Maps;
using Content.Shared.Movement.Pulling.Components;
using Content.Shared.Movement.Pulling.Systems;
using Content.Shared.Physics;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;
using Robust.Shared.Random;

namespace Content.Server.CMU14.Round.GunGame;

public sealed partial class CMUGunGameRuleSystem
{
    [Dependency] private SharedMapSystem _maps = default!;
    [Dependency] private AreaSystem _areas = default!;
    [Dependency] private TurfSystem _turf = default!;
    [Dependency] private PullingSystem _pulling = default!;
    [Dependency] private SharedBuckleSystem _buckle = default!;
    [Dependency] private ExamineSystemShared _examine = default!;

    internal void PrepareArena(CMUGunGameRuleComponent rule, MapId map, int players = 0)
    {
        Collect<AreaLabelComponent>();
        Collect<SpawnPointComponent>();
        Collect<XenoSpawnPointComponent>();
        Collect<ThreatSpawnMarkerComponent>();
        if (!ChooseCircle(rule, players))
            throw new InvalidOperationException($"No connected Gun Game spawn circle on {map}.");
        rule.NextMove = Timing.CurTime + rule.MoveInterval;

        void Collect<T>() where T : Component
        {
            var markers = EntityQueryEnumerator<T, TransformComponent>();
            while (markers.MoveNext(out _, out _, out var xform))
            {
                if (xform.MapID != map || xform.GridUid is not { } grid)
                    continue;

                var at = _transform.WithEntityId(xform.Coordinates, grid);
                if (!rule.Anchors.Exists(other => other.EntityId == grid &&
                        Vector2.DistanceSquared(other.Position, at.Position) < 36))
                    rule.Anchors.Add(at);
            }
        }
    }

    private bool ChooseCircle(CMUGunGameRuleComponent rule, int players)
    {
        RobustRandom.Shuffle(rule.Anchors);
        // Prefer a large connected spawn area in busy rounds. Bound the search on tight maps.
        var desired = Math.Max(12, players * rule.SpawnSpacing * rule.SpawnSpacing);
        var best = 0;
        var viable = 0;
        var next = EntityCoordinates.Invalid;
        foreach (var anchor in rule.Anchors)
        {
            if (!TryComp(anchor.EntityId, out MapGridComponent? grid) ||
                rule.Center.EntityId == anchor.EntityId &&
                Vector2.DistanceSquared(anchor.Position, rule.Center.Position) < rule.Radius * rule.Radius)
                continue;

            var center = _maps.CoordinatesToTile(anchor.EntityId, grid, anchor);
            var (spawns, count) = FindSpawns((anchor.EntityId, grid), center, rule);
            if (count < 12)
                continue;

            if (count > best)
            {
                best = count;
                next = _maps.GridTileToLocal(anchor.EntityId, grid, center);
                rule.Spawns = spawns;
            }
            if (++viable >= 4 || best >= desired)
                break;
        }
        if (best == 0)
            return false;
        rule.PreviousCenter = rule.Center;
        rule.Center = next;
        rule.RetrySpawnAt = TimeSpan.Zero;
        return true;
    }

    // Flood out from the marker so an isolated roof, closed building or island can't be a spawn.
    private (List<EntityCoordinates>[] Spawns, int Count)
        FindSpawns(Entity<MapGridComponent> grid, Vector2i center, CMUGunGameRuleComponent rule)
    {
        var start = rule.Radius + rule.SpawnOffset;
        var spawns = new List<EntityCoordinates>[3 * rule.SpawnSpacing];
        for (var i = 0; i < spawns.Length; i++)
            spawns[i] = new List<EntityCoordinates>();
        var limit = start + spawns.Length;
        var count = 0;
        var visited = new HashSet<Vector2i>();
        var open = new Queue<Vector2i>();
        open.Enqueue(center);
        while (open.TryDequeue(out var tile))
        {
            var distance = (tile - center).LengthSquared;
            if (distance >= limit * limit || !visited.Add(tile) || !Walkable(grid, tile))
                continue;

            var radius = MathF.Sqrt(distance);
            if (radius >= start)
            {
                spawns[(int) radius - start].Add(_maps.GridTileToLocal(grid, grid, tile));
                count++;
            }

            open.Enqueue(tile + new Vector2i(1, 0));
            open.Enqueue(tile - new Vector2i(1, 0));
            open.Enqueue(tile + new Vector2i(0, 1));
            open.Enqueue(tile - new Vector2i(0, 1));
        }
        return (spawns, count);
    }

    private bool Walkable(Entity<MapGridComponent> grid, Vector2i index)
    {
        if (!_maps.TryGetTileRef(grid, grid, index, out var tile) || tile.Tile.IsEmpty || _turf.IsSpace(tile))
            return false;

        // Planet maps can paint a void or hot lava directly onto otherwise walkable floor.
        var floor = _turf.GetContentTileDefinition(tile);
        if (floor.CMULava != null || floor.ID is "RMCVoid" or "RMCFloorEmpty" ||
            _turf.IsTileBlocked(tile, CollisionGroup.MobMask | CollisionGroup.BarricadeImpassable))
            return false;

        var anchored = _maps.GetAnchoredEntities(grid.Owner, grid.Comp, index);
        while (anchored.MoveNext(out var uid))
        {
            if (HasComp<ChasmComponent>(uid) || HasComp<CMUTerrainChasmComponent>(uid) ||
                HasComp<CMULavaComponent>(uid) || HasComp<TileFireComponent>(uid))
                return false;
        }
        return true;
    }

    internal EntityCoordinates? PickSpawn(CMUGunGameRuleComponent rule, CMUGunGamePlayer moving)
    {
        if (Timing.CurTime < rule.RetrySpawnAt)
            return null;

        var grid = rule.Center.EntityId;
        var tiles = Comp<MapGridComponent>(grid);
        var occupied = new List<MapCoordinates>(rule.Players.Count);
        var map = Transform(grid).MapID;
        foreach (var player in rule.Players.Values)
        {
            if (player == moving || player.Respawning || TerminatingOrDeleted(player.Body))
                continue;
            var position = _transform.GetMapCoordinates(player.Body);
            if (position.MapId == map)
                occupied.Add(position);
        }

        // Keep the most widely separated fallback in the same pass. A full tile of
        // clearance rules out sharing a spawn even with a fighter off the tile center.
        var spacing = rule.SpawnSpacing * rule.SpawnSpacing;
        var fallbackDistance = 0f;
        EntityCoordinates? fallback = null;
        const float sight = ExamineSystemShared.ExamineRange;
        var bestVisible = int.MaxValue;
        EntityCoordinates? best = null;
        foreach (var band in rule.Spawns)
        {
            if (band.Count == 0)
                continue;
            var first = RobustRandom.Next(band.Count);
            for (var i = 0; i < band.Count; i++)
            {
                var at = band[(first + i) % band.Count];
                var target = _transform.ToMapCoordinates(at);
                var nearest = float.MaxValue;
                foreach (var other in occupied)
                {
                    nearest = MathF.Min(nearest, Vector2.DistanceSquared(other.Position, target.Position));
                    if (nearest < spacing && (best != null || nearest <= fallbackDistance || nearest < 1f))
                        break;
                }
                if (nearest < spacing)
                {
                    if (best == null && nearest >= 1f && nearest > fallbackDistance
                        && Walkable((grid, tiles), _maps.CoordinatesToTile(grid, tiles, at)))
                    {
                        fallbackDistance = nearest;
                        fallback = at;
                    }
                    continue;
                }

                var visible = 0;
                foreach (var other in occupied)
                {
                    if (Vector2.DistanceSquared(other.Position, target.Position) > sight * sight ||
                        !_examine.InRangeUnOccluded(other, target, sight, null))
                        continue;
                    if (++visible >= bestVisible)
                        break;
                }
                // A floor may have collapsed or caught fire since the rotation began.
                if (visible >= bestVisible || !Walkable((grid, tiles), _maps.CoordinatesToTile(grid, tiles, at)))
                    continue;
                if (visible == 0)
                    return at;
                bestVisible = visible;
                best = at;
            }
        }

        // Only relax spacing after exhausting the entire rim, including exposed spots.
        best ??= fallback;
        if (best == null)
            rule.RetrySpawnAt = Timing.CurTime + TimeSpan.FromSeconds(0.5);
        return best;
    }

    private void UpdateCircle(CMUGunGameRuleComponent rule)
    {
        if (rule.RelocateAt is { } deadline)
        {
            if (Timing.CurTime < deadline)
                return;
            rule.RelocateAt = null;
            foreach (var player in rule.Players.Values)
                player.Relocating = !player.Respawning && !TerminatingOrDeleted(player.Body);
        }
        else
        {
            if (Timing.CurTime < rule.NextMove)
                return;
            rule.NextMove = Timing.CurTime + rule.MoveInterval;
            if (!ChooseCircle(rule, rule.Players.Count))
                return;

            foreach (var player in rule.Players.Values)
                player.Relocating = false;
            rule.RelocateAt = Timing.CurTime + rule.MoveWarning;
            var area = _areas.TryGetArea(rule.Center, out _, out var proto) ? proto.Name : Loc.GetString("cmu-gun-game-next-area");
            ChatManager.DispatchServerAnnouncement(Loc.GetString("cmu-gun-game-move",
                ("area", area), ("seconds", (int) rule.MoveWarning.TotalSeconds)));
        }

        foreach (var player in rule.Players.Values)
        {
            if (TryComp(player.Body, out CMUGunGameComponent? hud))
                SetDestination(rule, (player.Body, hud));
        }
    }

    private void TryRelocate(CMUGunGameRuleComponent rule, CMUGunGamePlayer player)
    {
        var center = _transform.ToMapCoordinates(rule.Center);
        var at = _transform.GetMapCoordinates(player.Body);
        if (at.MapId != center.MapId || Vector2.DistanceSquared(at.Position, center.Position) > rule.Radius * rule.Radius)
        {
            if (PickSpawn(rule, player) is not { } destination)
                return;
            Relocate(player.Body, destination);
            player.RadarVisibleAt = Timing.CurTime + RadarGrace;
        }
        player.Relocating = false;
    }

    private void SetDestination(CMUGunGameRuleComponent rule, Entity<CMUGunGameComponent> fighter)
    {
        fighter.Comp.Center = _transform.ToMapCoordinates(rule.Center);
        var from = rule.RelocateAt == null ? rule.Center : rule.PreviousCenter;
        fighter.Comp.PreviousCenter = _transform.ToMapCoordinates(from).Position;
        fighter.Comp.GridCenter = rule.Center.Position;
        fighter.Comp.PreviousGridCenter = from.Position;
        fighter.Comp.MoveDuration = rule.MoveWarning;
        fighter.Comp.Leader = rule.Leader;
        fighter.Comp.LeaderLevel = rule.LeaderLevel;
        fighter.Comp.Radius = rule.Radius;
        fighter.Comp.RelocateAt = rule.RelocateAt;
        Dirty(fighter);
    }

    private void Relocate(EntityUid body, EntityCoordinates at)
    {
        _containers.TryRemoveFromContainer(body, force: true);
        if (TryComp(body, out PullableComponent? target) && target.Puller != null)
            _pulling.TryStopPull(body, target);
        if (TryComp(body, out PullerComponent? puller) && puller.Pulling is { } pulled &&
            TryComp(pulled, out PullableComponent? pulledComp))
            _pulling.TryStopPull(pulled, pulledComp);
        if (TryComp(body, out BuckleComponent? buckle) && buckle.Buckled)
            _buckle.Unbuckle((body, buckle), null);
        _transform.SetCoordinates(body, at);
    }
}
