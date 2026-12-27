using System.Numerics;
using Content.Shared.Administration.Logs;
using Content.Shared.Item;
using Content.Shared.Projectiles;
using Content.Shared.Ghost.Components;
using Content.Shared.Mobs.Components;
using Content.Shared._RMC14.Areas;
using Robust.Shared.Map.Components;
using Robust.Shared.Physics.Components;
using Robust.Shared.Map;
using static Content.Shared.Administration.Logs.CMUIncidentReplay;

namespace Content.Server.Administration.Logs;

public sealed partial class CMUIncidentSceneSystem
{
    // Store one interval per placement of a loose item or movable prop. Movement
    // within a tick is coalesced so a container transfer never leaves a phantom item.
    internal sealed record RestingItem(int Id, string Prototype, string Name, int Map, Vector2 Position, byte Facing, DateTime Start)
    {
        public DateTime End = DateTime.MaxValue;
    }

    private readonly HashSet<EntityUid> _changedItems = new();
    private readonly Dictionary<EntityUid, RestingItem> _onGround = new();
    private const int MaxPlacements = 180000;

    private void InitializeGround()
    {
        // Movement and entity lifetime are handled alongside the terrain history.
        SubscribeLocalEvent<ItemComponent, ComponentShutdown>(ItemRemoved);
    }

    private void ItemRemoved(Entity<ItemComponent> ent, ref ComponentShutdown args) => _changedItems.Add(ent.Owner);

    private void ClearGround()
    {
        _changedItems.Clear();
        _onGround.Clear();
    }

    internal void FlushGround(DateTime now)
    {
        if (_world.GroundStart == default)
        {
            _world.GroundStart = now;
            var items = EntityQueryEnumerator<TransformComponent>();
            while (items.MoveNext(out var item, out var transform))
            {
                if (!transform.Anchored && transform.MapID != MapId.Nullspace &&
                    (transform.ParentUid == transform.GridUid || transform.ParentUid == transform.MapUid))
                    _changedItems.Add(item);
            }
        }

        foreach (var uid in _changedItems)
        {
            _onGround.TryGetValue(uid, out var before);
            if (!TerminatingOrDeleted(uid) && TryComp(uid, out TransformComponent? xform) &&
                xform.MapID != MapId.Nullspace &&
                (xform.ParentUid == xform.GridUid || xform.ParentUid == xform.MapUid) &&
                (xform.Anchored || HasComp<ItemComponent>(uid) || HasComp<PhysicsComponent>(uid)) &&
                !_containers.IsEntityInContainer(uid) && !HasComp<ProjectileComponent>(uid) &&
                !HasComp<GhostComponent>(uid) && !HasComp<AreaComponent>(uid) && !HasComp<MobStateComponent>(uid) &&
                !HasComp<MapGridComponent>(uid) && !HasComp<MapComponent>(uid) && !IsVehicle(uid) && !IsVehicleMarker(uid) &&
                MetaData(uid).EntityPrototype is { } proto)
            {
                var pos = _transform.GetWorldPosition(uid);
                var map = (int) xform.MapID;
                if (xform.Anchored)
                {
                    _dirtyRegions.Add(Region.At(map, pos.X, pos.Y));
                    if (before != null)
                    {
                        EndPlacement(before, now);
                        _onGround.Remove(uid);
                    }
                    continue;
                }
                var facing = unchecked((byte) (int) Math.Round(_transform.GetWorldRotation(uid).Theta * 256 / Math.Tau));
                if (before != null && before.Map == map && before.Facing == facing &&
                    Vector2.DistanceSquared(pos, before.Position) < 0.001f)
                    continue;
                if (_world.Placements < MaxPlacements && float.IsFinite(pos.X) && float.IsFinite(pos.Y))
                {
                    var name = Name(uid);
                    var item = new RestingItem(_world.Placements, proto.ID, name.Length <= 80 ? name : name[..80], map, pos, facing, now);
                    var region = Region.At(map, pos.X, pos.Y);
                    if (!_world.Ground.TryGetValue(region, out var items))
                        _world.Ground.Add(region, items = new());
                    items.Add(item);
                    _changedPlacements[item.Id] = item;
                    _world.Placements++;
                    _onGround[uid] = item;
                    if (before != null)
                        EndPlacement(before, now);
                    continue;
                }
            }
            if (before != null)
            {
                EndPlacement(before, now);
                _onGround.Remove(uid);
            }
        }
        _changedItems.Clear();
    }

    private void EndPlacement(RestingItem item, DateTime now)
    {
        item.End = now;
        _changedPlacements[item.Id] = item;
    }

    internal CMUFloorItem[]? GroundAt(int round, CMULogPoint origin, DateTime at, out bool crowded)
    {
        crowded = false;
        return round == _historyRound ? _world.GroundAt(origin, at, out crowded) : null;
    }

    internal sealed partial class ReplayWorld
    {
        internal readonly Dictionary<Region, List<RestingItem>> Ground = new();
        internal int Placements;
        internal DateTime GroundStart;

        internal CMUFloorItem[]? GroundAt(CMULogPoint origin, DateTime at, out bool crowded)
        {
            crowded = false;
            if (GroundStart == default || at < GroundStart)
                return null;
            crowded = Placements >= MaxPlacements;
            var region = Region.At(origin.Map, origin.X, origin.Y);
            var result = new List<CMUFloorItem>();
            var corner = new Vector2(origin.X - MapRadius, origin.Y - MapRadius);
            var start = at.AddMilliseconds(-RadiusMs);
            var end = at.AddMilliseconds(RadiusMs);
            for (var ring = 0; ring <= 2; ring++)
            for (var x = -ring; x <= ring; x++)
            for (var y = -ring; y <= ring; y++)
            {
                if (Math.Max(Math.Abs(x), Math.Abs(y)) != ring ||
                    !Ground.TryGetValue(new Region(origin.Map, region.X + x, region.Y + y), out var items))
                    continue;
                foreach (var item in items)
                {
                    if (item.Start > end || item.End <= start)
                        continue;
                    var p = item.Position - corner;
                    if (p.X < 0 || p.Y < 0 || p.X >= MapWidth || p.Y >= MapWidth)
                        continue;
                    if (result.Count == 512)
                    {
                        crowded = true;
                        return result.ToArray();
                    }
                    result.Add(new(item.Prototype, item.Name, (short) (p.X * 32), (short) (p.Y * 32), item.Facing,
                        (short) Math.Max(-RadiusMs, Math.Round((item.Start - at).TotalMilliseconds)),
                        (short) Math.Min(RadiusMs + 1, Math.Round((item.End - at).TotalMilliseconds))));
                }
            }
            return result.ToArray();
        }
    }
}
