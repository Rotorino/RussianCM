using System.Numerics;
using Content.Client.CMU14.Lighting;
using NUnit.Framework;
using Robust.Shared.Maths;

namespace Content.Tests.Client.CMU14.Lighting;

[TestFixture]
public sealed class CinematicLightingTurretTest
{
    [TestCase(0, 0)]
    [TestCase(0, 90)]
    [TestCase(90, -90)]
    [TestCase(67, 39)]
    [TestCase(-30, -117)]
    public void RotatingBarrelKeepsItsOffsetPivotAndBothMuzzleEdges(int hullDegrees, int turretDegrees)
    {
        var hull = Angle.FromDegrees(hullDegrees);
        var turret = Angle.FromDegrees(turretDegrees);
        var pivot = new Vector2(0.25f, -0.18f);
        var model = CinematicContactRenderer.TurretShape.Create(pivot, turret, new Vector2(1.2f, 1.5f),
            1.35f, 2.05f, 2.3f, 0.09f);
        var bounds = model.Bounds(hull).Enlarged(0.0001f);
        var center = hull.RotateVec(pivot);
        var world = hull + turret;
        Assert.That(bounds.Contains(center + world.RotateVec(new Vector2(-0.09f, -2.3f))), Is.True);
        Assert.That(bounds.Contains(center + world.RotateVec(new Vector2(0.09f, -2.3f))), Is.True);
        Assert.That(bounds.Contains(center + world.RotateVec(new Vector2(0.6f, 0.75f))), Is.True);
        Assert.That(bounds.Contains(center + world.RotateVec(new Vector2(0f, 2.3f))), Is.False);
    }

    [Test]
    public void ContactPassSkipsRaisedTopsButKeepsLateSupportsAndNearFloorParts()
    {
        var parts = new[]
        {
            Part(0.6f), // seat before legs
            Part(0f),
            Part(0.09f),
            Part(0.10f),
            Part(1.35f),
        };
        Assert.That(CinematicContactRenderer.ContactPartCount(parts), Is.EqualTo(3));
        Assert.That(CinematicContactRenderer.ContactPartCount(parts[..2]), Is.EqualTo(2));
        Assert.That(CinematicContactRenderer.ContactPartCount(parts[3..]), Is.Zero);
        Assert.That(parts[4].Min.Z, Is.EqualTo(1.35f), "The full lamp pass retains every part.");

        static CinematicContactRenderer.SolidPart Part(float bottom) =>
            new(new Vector3(0f, 0f, bottom), new Vector3(1f, 1f, bottom + 0.2f));
    }

    [Test]
    public void RemovingBarrelRestoresRoofBoundsAndChangesBatchIdentity()
    {
        var roof = CinematicContactRenderer.TurretShape.Create(Vector2.Zero, Angle.Zero,
            new Vector2(1f, 1.5f), 1.35f, 2.05f, 0f, 0.09f);
        var armed = roof with { Barrel = new Vector2(2.2f, 0.09f) };
        Assert.That(roof.Barrel, Is.EqualTo(Vector2.Zero));
        Assert.That(roof.Bounds(Angle.Zero).Bottom, Is.EqualTo(-0.75f));
        Assert.That(armed.Bounds(Angle.Zero).Bottom, Is.EqualTo(-2.2f));
        Assert.That(armed, Is.Not.EqualTo(roof));
        Assert.That(armed.Bounds(Angle.Zero).Top, Is.EqualTo(roof.Bounds(Angle.Zero).Top));
    }
}
