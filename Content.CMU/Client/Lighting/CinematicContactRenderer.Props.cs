using System.Numerics;
using Content.Shared._RMC14.Vehicle;
using Content.Shared._RMC14.Vendors;
using Content.Shared.Climbing.Components;
using Content.Shared.CMU14.CargoVehicle;
using Content.Shared.CMU14.Pool;
using Content.Shared.CMU14.Vehicle.Open;
using Content.Shared.Construction.Components;
using Content.Shared.Physics;
using Content.Shared.Placeable;
using Content.Shared.Vehicle.Components;
using Content.Shared.VendingMachines.Components;
using Robust.Client.GameObjects;
using Robust.Shared.Physics.Components;
using Depth = Content.Shared.DrawDepth.DrawDepth;

namespace Content.Client.CMU14.Lighting;

internal sealed partial class CinematicContactRenderer
{
    // Ground vehicles turn continuously. Keep the model in chassis space so
    // the receiver and the light ray can rotate through exactly the same angle.
    internal static bool UsesLocalAxes(IEntityManager entities, EntityUid uid) =>
        entities.HasComponent<GridVehicleMoverComponent>(uid)
        && (entities.HasComponent<VehicleWheelSlotsComponent>(uid)
            || entities.HasComponent<CMUOpenVehicleComponent>(uid)
            || entities.HasComponent<CMUCargoVehicleComponent>(uid)
            || entities.HasComponent<VehicleRideSurfaceComponent>(uid));

    private static Box2 FixtureBounds(IEntityManager entities, EntityUid uid) =>
        entities.System<EntityLookupSystem>().GetAABBNoContainer(uid, Vector2.Zero, Angle.Zero);

    private static Box2 HullBounds(IEntityManager entities, EntityUid uid)
    {
        if (entities.TryGetComponent<CMUOpenVehicleComponent>(uid, out var open))
            return open.HullBounds;
        if (!entities.TryGetComponent<VehicleRideSurfaceComponent>(uid, out var surface) || surface.Bounds.Count == 0)
            return FixtureBounds(entities, uid);

        // The walkable deck includes the tracks outside the collision hull.
        var deck = surface.Bounds[0];
        for (var i = 1; i < surface.Bounds.Count; i++)
            deck = deck.Union(surface.Bounds[i]);
        return deck;
    }

    private static GroundVolume VehicleProfile(IEntityManager entities, EntityUid uid)
    {
        var size = HullBounds(entities, uid).Size;
        var height = entities.HasComponent<VehicleRideSurfaceComponent>(uid) ? 2.05f
            : entities.HasComponent<CMUCargoVehicleComponent>(uid) ? 0.84f
            : entities.TryGetComponent<CMUOpenVehicleComponent>(uid, out var open) ? (open.WindshieldDown ? 0.85f : 1.25f)
            : Math.Clamp(size.X * 0.85f + 0.48f, 1.25f, 1.95f);
        return new GroundVolume(height, size, 0.35f);
    }

    private static int VehicleSolids(IEntityManager entities, EntityUid uid, int turns, float height, Span<SolidPart> parts)
    {
        var hull = HullBounds(entities, uid);
        if (hull.Width <= 0f || hull.Height <= 0f)
            return 0;

        // Coordinates are fractions of the actual local hull. The front is -Y.
        // Leave clearance below the chassis; only the tracks or tyres touch down.
        if (entities.HasComponent<VehicleRideSurfaceComponent>(uid))
        {
            if (parts.Length < 4)
                return 0;

            // The detachable turret has its own pivot and elevation above this hull.
            parts[0] = Body(0f, 0.04f, 0f, 0.18f, 0.96f, 0.58f);
            parts[1] = Body(0.82f, 0.04f, 0f, 1f, 0.96f, 0.58f);
            parts[2] = Body(0.13f, 0f, 0.21f, 0.87f, 1f, 0.83f);
            parts[3] = Body(0.06f, 0.08f, 0.58f, 0.94f, 0.91f, 1f);
            return 4;
        }

        if (parts.Length < 7)
            return 0;

        parts[0] = Body(0f, 0.09f, 0f, 0.16f, 0.30f, 0.33f);
        parts[1] = Body(0.84f, 0.09f, 0f, 1f, 0.30f, 0.33f);
        parts[2] = Body(0f, 0.70f, 0f, 0.16f, 0.91f, 0.33f);
        parts[3] = Body(0.84f, 0.70f, 0f, 1f, 0.91f, 0.33f);
        parts[4] = Body(0.04f, 0f, 0.16f, 0.96f, 1f, 0.50f);
        if (entities.TryGetComponent<CMUOpenVehicleComponent>(uid, out var open))
        {
            var windshield = Math.Clamp((open.EngineBay.Top - hull.Bottom) / hull.Height, 0.1f, 0.85f);
            parts[5] = Body(0.06f, 0.02f, 0.50f, 0.94f, windshield, open.WindshieldDown ? 1f : 0.68f);
            parts[6] = Body(0.10f, 0.71f, 0.50f, 0.90f, 0.97f, open.WindshieldDown ? 0.89f : 0.61f);
            if (open.WindshieldDown)
                return 7;
            if (parts.Length < 8)
                return 0;
            parts[7] = Body(0.05f, windshield - 0.04f, 0.65f, 0.95f, windshield, 1f);
            return 8;
        }

        var cargo = entities.HasComponent<CMUCargoVehicleComponent>(uid);
        parts[5] = Body(0.08f, 0.03f, 0.50f, 0.92f, 0.30f, cargo ? 1f : 0.66f);
        parts[6] = Body(0.09f, 0.30f, 0.50f, 0.91f, 0.93f, cargo ? 0.62f : 1f);
        return 7;

        SolidPart Body(float left, float front, float bottom, float right, float rear, float top) =>
            OrientedBox(new Vector3(hull.Left + hull.Width * left, hull.Bottom + hull.Height * front, height * bottom),
                new Vector3(hull.Left + hull.Width * right, hull.Bottom + hull.Height * rear, height * top), turns);
    }

    private static bool IsPost(IEntityManager entities, EntityUid uid, SpriteComponent sprite) =>
        sprite.NoRotation && sprite.DrawDepth == (int) Depth.Mobs && sprite.Offset.Y >= 0.4f
        && entities.HasComponent<AnchorableComponent>(uid) && entities.HasComponent<PhysicsComponent>(uid);

    private static int PostSolids(SpriteComponent sprite, int turns, float height, Span<SolidPart> parts)
    {
        if (parts.Length < 4)
            return 0;

        // The pedestrian signal shares the streetlight's tiny fixture, but its
        // wide frame puts the pole near one edge. Only model the visible head.
        var signal = MathF.Abs(sprite.Offset.X) > 0.4f;
        var flood = sprite.Offset.Y < 0.7f;
        var top = signal ? 0.56f : 0.79f;
        parts[0] = Section(flood ? 0.56f : 0.39f, 0.34f, 0f, 0.09f);
        parts[1] = Section(0.22f, 0.20f, 0.09f, 0.30f);
        parts[2] = Section(0.11f, 0.11f, 0.30f, top);
        parts[3] = Section(signal ? 0.30f : 0.90f, signal ? 0.22f : 0.18f, top, 1f);
        return 4;

        SolidPart Section(float width, float depth, float bottom, float upper) =>
            OrientedBox(new Vector3(-width * 0.5f, -depth * 0.5f, height * bottom),
                new Vector3(width * 0.5f, depth * 0.5f, height * upper), turns);
    }

    private static bool IsTable(IEntityManager entities, EntityUid uid) =>
        entities.HasComponent<CMUPoolTableComponent>(uid) ||
        entities.HasComponent<PlaceableSurfaceComponent>(uid) && entities.HasComponent<ClimbableComponent>(uid)
        && !entities.HasComponent<GlassTableComponent>(uid)
        && entities.TryGetComponent<PhysicsComponent>(uid, out var body)
        && body.CollisionLayer == (int) CollisionGroup.TableLayer;

    private static bool IsVendor(IEntityManager entities, EntityUid uid) =>
        (entities.HasComponent<CMAutomatedVendorComponent>(uid) || entities.HasComponent<VendingMachineComponent>(uid))
        && entities.HasComponent<PhysicsComponent>(uid);

    private static int FixtureSolids(Box2 bounds, bool table, int turns, float height, Span<SolidPart> parts)
    {
        if (bounds.Width < 0.25f || bounds.Height < 0.25f || parts.Length < (table ? 5 : 3))
            return 0;

        if (!table)
        {
            // Recessed plinth, cabinet, overhanging sign.
            parts[0] = Slab(0.07f, 0f, 0.09f);
            parts[1] = Slab(0.02f, 0.09f, 0.89f);
            parts[2] = Slab(0f, 0.89f, 1f);
            return 3;
        }

        parts[0] = Slab(0f, 0.78f, 1f);
        var radius = Math.Clamp(Math.Min(bounds.Width, bounds.Height) * 0.07f, 0.03f, 0.09f);
        for (var i = 0; i < 4; i++)
        {
            var x = (i & 1) == 0 ? bounds.Left + 2f * radius : bounds.Right - 2f * radius;
            var y = (i & 2) == 0 ? bounds.Bottom + 2f * radius : bounds.Top - 2f * radius;
            parts[i + 1] = OrientedBox(new Vector3(x - radius, y - radius, 0f),
                new Vector3(x + radius, y + radius, height * 0.78f), turns);
        }
        return 5;

        SolidPart Slab(float inset, float bottom, float top) =>
            OrientedBox(new Vector3(bounds.Left + inset, bounds.Bottom + inset, height * bottom),
                new Vector3(bounds.Right - inset, bounds.Top - inset, height * top), turns);
    }
}
