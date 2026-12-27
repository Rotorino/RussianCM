using System.Numerics;
using Content.Client.CMU14.PlanetSky;
using Content.Client.CMU14.Lighting;
using Content.Shared.CMU14.Lighting;
using Robust.Shared.Maths;
using static Content.Client.CMU14.Lighting.CinematicMaterialRenderer;
using NUnit.Framework;
using static Content.Client.CMU14.Lighting.CinematicAtmosphereRenderer;

namespace Content.Tests.Client.CMU14.Lighting;

[TestFixture]
public sealed class CinematicLightingAtmosphereTest
{
    [Test]
    public void CrossingTheBeamLimitDoesNotSwitchOnAFullStrengthLight()
    {
        var entering = BeamGain(1.001f, 1f);
        var passing = BeamGain(1.1f, 1f);
        var clear = BeamGain(2f, 1f);
        Assert.Multiple(() =>
        {
            Assert.That(BeamGain(1f, 1f), Is.Zero);
            Assert.That(entering, Is.InRange(0f, 0.001f));
            Assert.That(passing, Is.GreaterThan(entering).And.LessThan(clear));
            Assert.That(clear, Is.EqualTo(BeamGain(2f, 0f)).And.Positive);
        });
    }

    [Test]
    public void DistantSmokeAndRainCannotReserveOrDimSteadyBeams()
    {
        var steady = new CinematicLightSource
        {
            Energy = 1f,
            Radius = 2f,
            Score = 1f,
            Profile = new CMUCinematicLightProfilePrototype { Atmosphere = 1f },
        };
        var flash = steady with
        {
            Score = 100f,
            Profile = new CMUCinematicLightProfilePrototype { Atmosphere = 1f, PulseDuration = 0.16f },
        };
        var smoke = new Box2(7f, 7f, 10f, 10f);
        var rain = new Box2(-12f, -4f, -11f, 4f);
        var queries = 0;
        bool InRange(Vector2 position, float radius)
        {
            queries++;
            return Reaches(position, radius * radius, smoke) || Reaches(position, radius * radius, rain);
        }

        var slots = new (int Index, float Weight)[3]; // Two beams and a challenger.
        var inSmoke = flash with { Position = new Vector2(6f, 8f), Score = 5f };
        var inRain = flash with { Position = new Vector2(-10f, 0f), Score = 4f };
        Assert.That(SelectBeams([flash, steady, inSmoke, inRain], slots, InRange), Is.EqualTo(2));
        Assert.That(slots[0], Is.EqualTo((1, 1f)), "The pulse cutoff must not dim a steady beam.");
        Assert.That(slots[1].Index, Is.EqualTo(2), "A distant flash cannot take the local flash's slot.");
        Assert.That(slots[1].Weight, Is.EqualTo(BeamGain(5f, 4f)));
        Assert.That(SelectBeams([steady, flash], slots, InRange), Is.EqualTo(1));
        Assert.That(SelectBeams([steady, inRain], slots, null), Is.EqualTo(1));
        queries = 0;
        Assert.That(SelectBeams([inSmoke, steady, inRain, steady], slots, InRange), Is.EqualTo(2));
        Assert.That(queries, Is.Zero, "No medium searches at capacity.");
        Assert.That(slots[0].Index, Is.EqualTo(1));
        Assert.That(slots[1].Index, Is.EqualTo(3));
    }

    [Test]
    public void ClearAirDoesNotTurnTheLightRadiusIntoFog()
    {
        Assert.Multiple(() =>
        {
            Assert.That(VolumeDensity(1f, true, false, null, 0f), Is.Zero);
            Assert.That(VolumeDensity(1f, true, true, null, 0f), Is.Zero);
            Assert.That(VolumeDensity(1f, false, true, null, 0f), Is.Zero);
            Assert.That(VolumeDensity(1f, true, true, null, 0.5f), Is.Positive);
            Assert.That(VolumeDensity(1f, false, true, null, 0.5f), Is.Zero);
            Assert.That(VolumeDensity(1f, false, true, 0.4f, 0f), Is.Positive);
        });
    }

    [Test]
    public void DisablingAtmosphereSuppressesWeatherAndMotes()
    {
        Assert.Multiple(() =>
        {
            Assert.That(VolumeDensity(0f, true, true, 1f, 1f), Is.Zero);
            Assert.That(MoteFlow(true, false, true, Vector2.One, 0f), Is.EqualTo(Vector4.Zero));
        });
    }

    [Test]
    public void ExposedPrecipitationScattersAndTheRoadDriesByRoundTime()
    {
        var sky = default(CMUWindSystem.Sky);
        var half = FilmWetness(1f, 0f, 30f);
        Assert.Multiple(() =>
        {
            Assert.That(WeatherDensity(sky), Is.Zero);
            Assert.That(WeatherDensity(sky with { Storm = 1f, Rain = 1f }), Is.Positive);
            Assert.That(WeatherDensity(sky with { Ash = 1f, Sand = 1f, Snow = 1f }), Is.EqualTo(0.85f));
            Assert.That(half, Is.EqualTo(0.5f));
            Assert.That(FilmWetness(half, 0f, 30f), Is.Zero);
            Assert.That(FilmWetness(half, 0.75f, 5f), Is.EqualTo(0.75f));
            Assert.That(FilmWetness(1f, 0f, 90f), Is.Zero);
        });
    }

    [TestCase(true)]
    [TestCase(false)]
    public void ReducedMotionFreezesBothAmbientWindAndFallbackBreeze(bool hasClimate)
    {
        var before = MoteFlow(true, true, hasClimate, new Vector2(12f, 3f), 0.3f);
        var after = MoteFlow(true, true, hasClimate, new Vector2(14f, 6f), 0.3f);
        Assert.Multiple(() =>
        {
            Assert.That(after, Is.EqualTo(before));
            Assert.That(after.Z, Is.Zero);
            Assert.That(after.W, Is.Positive);
            Assert.That(MoteFlow(true, false, hasClimate, new Vector2(12f, 3f), 0.3f), Is.Not.EqualTo(before));
            Assert.That(MoteFlow(false, false, hasClimate, new Vector2(12f, 3f), 0.3f), Is.EqualTo(Vector4.Zero));
        });
    }
}
