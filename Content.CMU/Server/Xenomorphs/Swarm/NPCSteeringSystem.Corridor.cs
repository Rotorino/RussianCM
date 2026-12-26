using System.Numerics;
using System.Linq;
using Content.Server.NPC.Components;
using Content.Server.NPC.Pathfinding;
using Content.Shared.NPC;
using Robust.Shared.Map;
using Robust.Shared.Physics.Dynamics;
using Robust.Shared.Physics.Systems;

namespace Content.Server.NPC.Systems;

public sealed partial class NPCSteeringSystem
{
    [Dependency] private RayCastSystem _corridorCast = default!;

    private void RefreshGroupRoute(NPCSteeringComponent steering, TransformComponent xform, TimeSpan now)
    {
        var position = xform.Coordinates;
        if (steering.GroupProgressPosition is not {} previous ||
            !previous.TryDistance(EntityManager, position, out var distance) || distance > 0.25f ||
            steering.Status == SteeringStatus.InRange || _doAfter.IsRunning(steering.DoAfterId))
        {
            steering.GroupProgressPosition = position;
            steering.GroupRetryAt = now + TimeSpan.FromSeconds(1.5);
            steering.GroupRetries = 0;
            return;
        }
        if (now < steering.GroupRetryAt || steering.Pathfind || steering.GroupRetries >= 2)
            return;

        steering.GroupRetries++;
        steering.GroupRetryAt = now + TimeSpan.FromSeconds(1.5);
        steering.CurrentPath.Clear();
        steering.DoAfterId = null;
        steering.Status = SteeringStatus.Moving;
        ResetStuck(steering, position);
    }

    private Vector2 FollowSwarmCorridor(EntityUid uid, NPCSteeringComponent steering, TransformComponent xform,
        Angle offsetRot, Vector2 fallback)
    {
        steering.CorridorAim = null;
        // A new short combat step may replace a goal that was already reached.
        // Native seek can supply zero while its path request is still pending.
        // Allow a checked direct leg to that new point in the same physics tick.
        var contact = steering.ImmediateContactStep && steering.Status != SteeringStatus.NoPath &&
            steering.Coordinates.TryDistance(EntityManager, xform.Coordinates, out var gap) && gap <= 2.5f;
        if (!contact && (fallback == Vector2.Zero || steering.Status != SteeringStatus.Moving) ||
            _doAfter.IsRunning(steering.DoAfterId) || xform.GridUid is not {} grid ||
            _transform.GetGrid(steering.Coordinates) != grid)
            return fallback;
        if (contact && _transform.GetMapCoordinates(uid).InRange(_transform.ToMapCoordinates(steering.Coordinates), steering.Range))
            return Vector2.Zero;

        var nearby = _entSetPool.Get();
        _lookup.GetEntitiesInRange(uid, 0.9f, nearby, LookupFlags.Dynamic | LookupFlags.Approximate);
        var world = _transform.GetWorldPosition(xform);
        var crowded = false;
        foreach (var other in nearby)
        {
            if (other == uid || !IsSwarmLesser(other) || Vector2.DistanceSquared(_transform.GetWorldPosition(other), world) >= 0.81f)
                continue;
            crowded = true;
            break;
        }
        _entSetPool.Return(nearby);
        if (crowded)
            return fallback;

        var (layer, mask) = _physics.GetHardCollision(uid);
        bool Open(PathPoly p) => p.GraphUid == grid && p.IsValid() &&
            (p.Data.Flags & (PathfindingBreadcrumbFlag.Space | PathfindingBreadcrumbFlag.Climb | PathfindingBreadcrumbFlag.Hazard)) == 0 &&
            (p.Data.CollisionMask & layer) == 0 && (p.Data.CollisionLayer & mask) == 0;

        var origin = _transform.ToCoordinates(grid, _transform.GetMapCoordinates(uid)).Position;
        var nodes = contact ? Array.Empty<PathPoly>() : steering.CurrentPath.Take(16).TakeWhile(Open).ToArray();
        // A short combat step intentionally skips the cached nodes. Still
        // sweep to the goal when the route has already arrived from pathfinding.
        var goToGoal = contact || nodes.Length == steering.CurrentPath.Count;
        for (var i = goToGoal ? nodes.Length : nodes.Length - 1; i >= 0; i--)
        {
            var aim = i == nodes.Length
                ? _transform.ToCoordinates(grid, _transform.ToMapCoordinates(steering.Coordinates))
                : nodes[i].Coordinates;
            var delta = aim.Position - origin;
            if (delta.LengthSquared() is < 0.0001f or > 144f)
                continue;

            var steps = (int)MathF.Ceiling(delta.Length() * 8);
            var clear = true;
            for (var step = 1; step <= steps; step++)
            {
                var sample = new EntityCoordinates(grid, origin + delta * (step / (float)steps));
                if (_pathfindingSystem.GetPoly(sample) is {} poly && Open(poly))
                    continue;
                clear = false;
                break;
            }
            var end = _transform.ToMapCoordinates(aim);
            if (!clear || !CanMoveStraightTo(uid, end))
                continue;

            // Keep the chosen node for normal arrival, interaction and stuck handling.
            var skip = Math.Min(i, nodes.Length - 1);
            for (var j = 0; j < skip; j++)
                steering.CurrentPath.Dequeue();
            steering.CorridorAim = aim;
            return offsetRot.RotateVec(Vector2.Normalize(end.Position - world));
        }
        return fallback;
    }

    public bool CanMoveStraightTo(EntityUid uid, MapCoordinates target)
    {
        var body = _physics.GetPhysicsTransform(uid);
        foreach (var fixture in _fixturesQuery.GetComponent(uid).Fixtures.Values)
        {
            if (!fixture.Hard)
                continue;
            var filter = new QueryFilter { LayerBits = fixture.CollisionLayer, MaskBits = fixture.CollisionMask,
                IsIgnored = other => other == uid };
            var blocked = false;
            _corridorCast.CastShape(target.MapId, fixture.Shape, body, target.Position - body.Position, filter,
                (FixtureProxy proxy, Vector2 point, Vector2 normal, float fraction, ref RayResult result) =>
                {
                    blocked = true;
                    return 0;
                });
            if (blocked)
                return false;
        }
        return true;
    }
}
