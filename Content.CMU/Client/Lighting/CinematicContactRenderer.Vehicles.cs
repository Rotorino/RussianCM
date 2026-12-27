using System.Numerics;
using Content.Shared._RMC14.Vehicle;
using Content.Shared._RMC14.Weapons.Ranged;
using Content.Shared.CMU14.Vehicle.Open;
using Content.Shared.Vehicle.Components;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;

namespace Content.Client.CMU14.Lighting;

internal sealed partial class CinematicContactRenderer
{
    // Local parts survive chassis motion and independent changes to the roof mount.
    // The slot releases this data together with the entity's other cached geometry.
    private sealed class VehicleModel
    {
        public Box2 Hull;
        public float Height;
        public float EngineBayTop;
        public int Count;
        public Box2 Contact;
        public TurretShape Turret;
    }

    internal readonly record struct TurretShape(Vector4 Pose, Vector4 Shape, Vector2 Barrel)
    {
        // Accessory sprites are children of the vehicle. Express the roof in the
        // same coordinate system as the tracks, without snapping either rotation.
        internal static TurretShape Create(Vector2 pivot, Angle rotation, Vector2 size, float bottom,
            float top, float length, float radius)
        {
            var axis = rotation.ToVec();
            return new TurretShape(new Vector4(pivot.X, pivot.Y, axis.X, axis.Y),
                new Vector4(size * 0.5f, bottom, top),
                length > size.Y * 0.5f ? new Vector2(length, radius) : default);
        }

        internal Box2 Bounds(Angle chassis)
        {
            var right = chassis.RotateVec(new Vector2(Pose.Z, Pose.W));
            var front = new Vector2(right.Y, -right.X);
            var pivot = chassis.RotateVec(new Vector2(Pose.X, Pose.Y));
            var half = Vector2.Abs(right) * Shape.X + Vector2.Abs(front) * Shape.Y;
            var roof = new Box2(pivot - half, pivot + half);
            if (Barrel.X <= 0f)
                return roof;
            var tip = pivot + front * Barrel.X;
            var width = Vector2.Abs(right) * Barrel.Y;
            return roof.Union(new Box2(tip - width, tip + width));
        }
    }

    private Pose PrepareVehicle(AtlasCell cell, in Caster caster, in Pose pose)
    {
        var hull = HullBounds(_entities, caster.Uid);
        var tracked = _entities.HasComponent<VehicleRideSurfaceComponent>(caster.Uid);
        var height = tracked ? pose.Height * 0.66f : pose.Height;
        var bay = _entities.TryGetComponent<CMUOpenVehicleComponent>(caster.Uid, out var open)
            ? open.EngineBay.Top : 0f;
        var model = cell.Vehicle ??= new VehicleModel();
        if (model.Count == 0 || !model.Hull.Equals(hull) || model.Height != height || model.EngineBayTop != bay)
        {
            model.Hull = hull;
            model.Height = height;
            model.EngineBayTop = bay;
            model.Count = VehicleSolids(_entities, caster.Uid, 0, height, cell.Parts);
        }
        cell.PartCount = model.Count;
        if (model.Count == 0)
            return pose;

        model.Contact = Matrix3Helpers.CreateTransform(Vector2.Zero, caster.Rotation).TransformBox(hull);
        model.Turret = ReadTurret(caster.Uid, hull.Size, tracked, height, tracked ? pose.Height : height + 0.34f);
        var bounds = model.Contact;
        if (model.Turret.Shape.W > 0f)
            bounds = bounds.Union(model.Turret.Bounds(caster.Rotation));

        return pose with
        {
            SolidAxis = caster.Rotation.ToVec(),
            SolidBounds = bounds,
            PhysicalHeight = Math.Max(height, model.Turret.Shape.W),
        };
    }

    private TurretShape ReadTurret(EntityUid vehicle, Vector2 size, bool tracked, float bottom, float top)
    {
        // VehicleTurretVisualSystem has already interpolated and positioned these
        // children. The weapon in its container does not follow the rendered yaw.
        var transform = _entities.GetComponent<TransformComponent>(vehicle);
        var children = transform.ChildEnumerator;
        TransformComponent? mount = null;
        var root = EntityUid.Invalid;
        while (children.MoveNext(out var child))
        {
            if (!TryMount(child, out var weapon, out var visual)
                || _entities.HasComponent<VehicleTurretAttachmentComponent>(weapon))
                continue;
            mount = visual;
            root = weapon;
            break;
        }
        if (mount == null)
            return default;

        var pivot = mount.LocalPosition;
        var front = mount.LocalRotation.ToWorldVec();
        var length = 0f;
        // Some weapons (the gun jeep) share the mount sprite. Their physical
        // muzzle length is on the inserted item, without a second overlay.
        if (_entities.TryGetComponent<TransformComponent>(root, out var turret))
        {
            var sockets = turret.ChildEnumerator;
            while (sockets.MoveNext(out var item))
            {
                if (_entities.TryGetComponent<CMUVehicleGunOriginComponent>(item, out var integrated))
                    length = Math.Max(length, integrated.Barrel);
            }
        }

        children = transform.ChildEnumerator;
        while (children.MoveNext(out var child))
        {
            if (!TryMount(child, out var weapon, out var visual))
                continue;
            // Use the authored, local muzzle distance. A screen-space lift in
            // the flash, or a cursor beyond the muzzle, must not tilt the shadow.
            float extension;
            if (_entities.TryGetComponent<CMUVehicleGunOriginComponent>(weapon, out var origin))
                extension = origin.Barrel;
            else if (_entities.TryGetComponent<GunMuzzleOffsetComponent>(weapon, out var gun))
                extension = -(gun.UseDirectionalOffsets ? gun.OffsetSouth.Y : gun.Offset.Y) - gun.MuzzleOffset.Y;
            else
                continue;
            // The four sprite directions have different perspective offsets.
            // Measure an attachment and its muzzle in the same south-facing
            // reference frame so the barrel never changes length while turning.
            var offset = weapon != root && _entities.TryGetComponent<VehicleTurretComponent>(weapon, out var hardpoint)
                ? -_entities.System<VehicleTurretSystem>().GetPixelOffset(hardpoint, Angle.Zero).Y / EyeManager.PixelsPerMeter
                : Vector2.Dot(visual.LocalPosition - pivot, front);
            length = Math.Max(length, offset + extension);
        }

        var roof = tracked ? size * new Vector2(0.54f, 0.41f) : Vector2.Min(size * 0.35f, new Vector2(0.68f));
        return TurretShape.Create(pivot, mount.LocalRotation, roof, bottom, top,
            Math.Min(length, size.Y), tracked ? 0.095f : 0.055f);
    }

    private bool TryMount(EntityUid child, out EntityUid weapon, out TransformComponent visual)
    {
        weapon = default;
        visual = default!;
        if (!_entities.TryGetComponent<VehicleTurretVisualComponent>(child, out var turret)
            || !_entities.TryGetEntity(turret.Turret, out var uid)
            || !_entities.TryGetComponent<SpriteComponent>(child, out var sprite) || sprite.Color.A < 0.98f)
            return false;
        weapon = uid.Value;
        visual = _entities.GetComponent<TransformComponent>(child);
        return _visibility.VisibleSurface(child, visual);
    }
}
