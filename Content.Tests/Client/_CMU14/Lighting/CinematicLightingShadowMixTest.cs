using System.Numerics;
using NUnit.Framework;
using Robust.Shared.Maths;
using static Content.Client.CMU14.Lighting.CinematicLightingGeometry;

namespace Content.Tests.Client.CMU14.Lighting;

[TestFixture]
public sealed class CinematicLightingShadowMixTest
{
    [TestCase(3, 4)]
    [TestCase(4, 5)]
    [TestCase(4, 12)]
    public void EqualLampsPastTheBudgetRetainDirectionalShadows(int slots, int lamps)
    {
        var weight = ShadowWeight(4f, 6f, 1f);
        var total = lamps * weight;
        var gain = ShadowStrength(weight, total, weight);

        Assert.That(gain, Is.GreaterThan(0.002f), "A tie must survive the projection threshold.");
        Assert.That(gain * slots, Is.LessThan(ShadowStrength(weight, weight, 0f)));
        Assert.That(ShadowStrength(weight, total + weight, weight), Is.LessThan(gain),
            "A lamp outside the projection budget still provides fill light.");
        Assert.That(ShadowStrength(weight, total, weight * 0.999f), Is.EqualTo(gain).Within(0.0001f));
    }

    [Test]
    public void LightSharesUseLinearLuminanceAndRange()
    {
        var white = ShadowLuminance(Color.White);
        var red = ShadowLuminance(new Color(1f, 0f, 0f));
        var blue = ShadowLuminance(new Color(0f, 0f, 1f));
        var grey = ShadowLuminance(new Color(0.5f, 0.5f, 0.5f));
        Assert.That(white, Is.EqualTo(1f).Within(0.0001f));
        Assert.That(grey, Is.EqualTo(0.214f).Within(0.001f));
        Assert.That(red, Is.GreaterThan(blue));
        Assert.That(ShadowLuminance(Color.Black), Is.Zero);

        var key = ShadowWeight(4f, 6f, white);
        var fill = ShadowWeight(4f, 6f, blue);
        var stronger = ShadowWeight(4f, 6f, blue * 2f);
        Assert.That(stronger, Is.EqualTo(fill * 2f).Within(0.0001f));
        Assert.That(ShadowWeight(4f, 3f, blue), Is.LessThan(fill));
        Assert.That(ShadowStrength(key, key + fill, 0f), Is.GreaterThan(ShadowStrength(fill, key + fill, 0f)));
        Assert.That(ShadowStrength(key, key + stronger, 0f), Is.LessThan(ShadowStrength(key, key + fill, 0f)));
    }

    [Test]
    public void TubeWidthDependsOnTheRenderedAxisAndLiveSpan()
    {
        var lamp = new Vector2(0.55f, 0.06f);
        var broad = ShadowPenumbra(Vector2.UnitX, Vector2.UnitY, 0.4f, lamp, 3f, 1f);
        var end = ShadowPenumbra(Vector2.UnitX, Vector2.UnitX, 0.4f, lamp, 3f, 1f);
        var shortTube = ShadowPenumbra(Vector2.UnitX, Vector2.UnitY, 0.2f, lamp, 3f, 1f);
        Assert.That(broad, Is.GreaterThan(shortTube));
        Assert.That(shortTube, Is.GreaterThan(end));
        Assert.That(ShadowPenumbra(Vector2.UnitY, -Vector2.UnitX, 0.4f, lamp, 3f, 1f), Is.EqualTo(broad));
    }

    [Test]
    public void PenumbraGrowsFromTheFootAndNarrowsWithDistance()
    {
        var lamp = new Vector2(0.25f);
        float Width(float distance, float length) =>
            ShadowPenumbra(Vector2.UnitY, Vector2.UnitX, 0.25f, lamp, distance, length);

        Assert.That(Width(2f, 0f), Is.Zero);
        Assert.That(Width(2f, 0.2f), Is.LessThan(Width(2f, 1f)));
        Assert.That(Width(6f, 1f), Is.LessThan(Width(2f, 1f)));
        Assert.That(Width(0.01f, 2f), Is.InRange(0f, 0.16f));
        Assert.That(ShadowPenumbra(Vector2.UnitY, Vector2.UnitY, 0.25f, lamp, 2f, 1f),
            Is.EqualTo(Width(2f, 1f)).Within(0.0001f));
    }
}
