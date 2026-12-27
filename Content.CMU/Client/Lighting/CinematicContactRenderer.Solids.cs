using System.Numerics;
using Content.Shared._RMC14.Crate;
using Content.Shared.Chemistry.Components;
using Content.Shared.CMU14.Climbing;
using Content.Shared.CMU14.TacticalMap.Reconstruction;
using Content.Shared.Foldable;
using Content.Shared.Item;
using Content.Shared.Mobs.Components;
using Content.Shared.Storage.Components;
using Content.Shared.Vehicle.Components;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.Lighting;

internal sealed partial class CinematicContactRenderer
{
    // Bounds relative to the entity origin. Vehicles may keep their local axes. Z = 0 is the floor.
    internal readonly record struct SolidPart(Vector3 Min, Vector3 Max, bool Round = false);

    internal static int GetSolids(IEntityManager entities, EntityUid uid, Angle rotation, bool rail,
        float height, Vector2 size, Span<SolidPart> parts, bool localVehicle = false)
    {
        if (parts.IsEmpty || entities.HasComponent<MobStateComponent>(uid))
            return 0;

        // Match the quarter turns encoded by CMUTacticalReconstructionSystem.
        var turns = (int) Math.Round(rotation.Theta / (Math.PI / 2)) & 3;
        if (entities.HasComponent<VehicleComponent>(uid))
            return UsesLocalAxes(entities, uid) ? VehicleSolids(entities, uid, localVehicle ? 0 : turns, height, parts) : 0;
        if (rail)
            return RailSolids(entities.HasComponent<CMUVaultOnBumpRailingComponent>(uid), height, size, turns, parts);

        if (entities.TryGetComponent<FoldableComponent>(uid, out var folding)
            && entities.System<FoldableSystem>().IsFolded(uid, folding))
            return 0;

        // Unfolded chairs can still have ItemComponent. Keep the gaps between
        // supports and the space underneath elevated surfaces.
        if (entities.TryGetComponent<CMUReconFurnitureComponent>(uid, out var furniture)
            && Furniture.TryGetValue(furniture.Material, out var model))
        {
            var geometry = model.Turns[turns];
            if (geometry.Length > CMUReconFurniture.MaxParts || geometry.Length > parts.Length)
                return 0;
            geometry.AsSpan().CopyTo(parts);
            return geometry.Length;
        }

        if (entities.HasComponent<ItemComponent>(uid))
            return 0;

        if (entities.TryGetComponent<SpriteComponent>(uid, out var sprite) && IsPost(entities, uid, sprite))
            return PostSolids(sprite, turns, height, parts);
        if (IsVendor(entities, uid))
            return FixtureSolids(FixtureBounds(entities, uid), false, turns, height, parts);

        var crate = entities.HasComponent<CrateOpenableComponent>(uid);
        if (!crate && !entities.HasComponent<ReagentTankComponent>(uid))
        {
            if (!entities.TryGetComponent<EntityStorageComponent>(uid, out var storage))
                return IsTable(entities, uid) ? FixtureSolids(FixtureBounds(entities, uid), true, turns, height, parts) : 0;
            if (storage.Open)
                return 0;
        }

        // GroundProfile already distinguished narrow drums from wide wooden
        // crates using their fixtures. Use the drum width as the true diameter.
        if (crate && size.X < height)
        {
            var radius = new Vector2(size.X * 0.5f);
            parts[0] = new SolidPart(new Vector3(-radius, 0f), new Vector3(radius, height), Round: true);
        }
        else
        {
            var half = size * 0.5f;
            parts[0] = OrientedBox(new Vector3(-half, 0f), new Vector3(half, height), turns);
        }
        return 1;
    }

    private static int RailSolids(bool open, float height, Vector2 size, int turns, Span<SolidPart> parts)
    {
        if (parts.Length < 4)
            return 0;

        // The unrotated fixture runs along the south edge of the cell.
        // Match AddGround's centre and rotate the offset together with the bars.
        const float edge = -0.375f;
        var half = size.X * 0.5f;
        var post = open ? 0.08f : 0.13f;
        var outer = half - 0.035f;
        parts[0] = Beam(-outer, -outer + post, 0f, 0.86f, 1f);
        parts[1] = Beam(outer - post, outer, 0f, 0.86f, 1f);
        parts[2] = Beam(-half, half, 0.86f, 1f, 0.85f);
        parts[3] = open
            ? Beam(-outer + post, outer - post, 0.38f, 0.49f, 0.55f)
            : Beam(-outer + post, outer - post, 0.10f, 0.86f, 0.80f);
        return 4;

        SolidPart Beam(float left, float right, float bottom, float top, float depth)
        {
            var extent = size.Y * depth * 0.5f;
            return OrientedBox(new Vector3(left, edge - extent, bottom * height),
                new Vector3(right, edge + extent, top * height), turns);
        }
    }

    private static SolidPart OrientedBox(Vector3 min, Vector3 max, int turns)
    {
        // Exact axis swaps avoid thin seams between adjacent parts.
        var a = Rotate(min, turns);
        var b = Rotate(max, turns);
        return new SolidPart(Vector3.Min(a, b), Vector3.Max(a, b));

        static Vector3 Rotate(Vector3 p, int turns) => turns switch
        {
            1 => new Vector3(-p.Y, p.X, p.Z),
            2 => new Vector3(-p.X, -p.Y, p.Z),
            3 => new Vector3(p.Y, -p.X, p.Z),
            _ => p
        };
    }
}
