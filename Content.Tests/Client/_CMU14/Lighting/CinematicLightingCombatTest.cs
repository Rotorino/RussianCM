using System.Numerics;
using Content.Client.CMU14.Lighting;
using NUnit.Framework;
using Robust.Shared.Maths;

namespace Content.Tests.Client.CMU14.Lighting;

[TestFixture]
public sealed class CinematicLightingCombatTest
{
    [Test]
    public void ExplosionPeakSurvivesTheNativeEnergyClamp()
    {
        var peak = CinematicReactiveLightSystem.LightEnergy("CMUExplosion", 12f);
        var flare = CinematicReactiveLightSystem.LightEnergy("CMUExplosion", 6f);
        var fading = CinematicReactiveLightSystem.LightEnergy("CMUExplosion", 3f);
        Assert.That(peak, Is.LessThan(3f).And.GreaterThan(flare));
        Assert.That(flare, Is.GreaterThan(fading));
        Assert.That(fading, Is.GreaterThan(1f));
        Assert.That(CinematicReactiveLightSystem.LightEnergy("CMUExplosion", 0f), Is.Zero);
        Assert.That(CinematicReactiveLightSystem.LightEnergy("CMUMuzzleFlash", 6f), Is.EqualTo(3f));
    }

    [TestCase(0, 1, 0)]
    [TestCase(90, 0, 1)]
    [TestCase(180, -1, 0)]
    [TestCase(270, 0, -1)]
    public void ExhaustAndBarrelFollowOppositeDirections(int degrees, int x, int y)
    {
        var angle = Angle.FromDegrees(degrees);
        var rifle = CinematicReactiveLightSystem.MuzzleAxis("CMUMuzzleFlash", angle);
        var launcher = CinematicReactiveLightSystem.MuzzleAxis("CMULauncherFlash", angle);
        Assert.That(Vector3.Distance(rifle, new Vector3(x, y, 0)), Is.LessThan(0.0001f));
        Assert.That(Vector3.Distance(launcher, new Vector3(-x, -y, 1)), Is.LessThan(0.0001f));
        Assert.That(CinematicReactiveLightSystem.MuzzleAxis("CMUExplosion", angle), Is.EqualTo(Vector3.Zero));
    }
}
