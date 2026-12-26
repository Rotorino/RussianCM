using System.Numerics;
using Content.Client.CMU14.ThreeD.Scene;
using NUnit.Framework;
using Robust.Shared.GameObjects;
using Robust.Shared.Maths;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DThinPartTest
{
    private static CMU3DSceneBox Panel(float halfWidth) =>
        new(new Vector3(0, 1, 0), new Vector3(.2f, halfWidth, .4f), 0, Color.White, new EntityUid(9));

    [Test]
    public void ThinDetailKeepsSourceAndMatchesPicking()
    {
        var encoding = new CMU3DSceneEncoding();
        var detail = Panel(.0001f);
        var support = detail with { Center = new Vector3(0, 1, -.6f), HalfSize = new Vector3(.3f, .3f, .2f) };
        encoding.Build([support, detail]);
        Assert.That(encoding.AcceptedBoxes, Is.EqualTo(2));
        var unit = 1f / CMU3DSceneEncoding.HalfSizeScale;
        Assert.That(CMU3DSceneEncoding.Quantize(detail).HalfSize.Y, Is.EqualTo(unit));
        Assert.That(encoding.TryPick(Vector3.Zero, Vector3.UnitY, out var hit), Is.True);
        Assert.That(hit.Source, Is.EqualTo(detail.Source));
        Assert.That(hit.Distance, Is.EqualTo(1 - unit).Within(.00001f));
    }

    [Test]
    public void PackedDimensionsMatchOnAllAxes()
    {
        var encoding = new CMU3DSceneEncoding();
        var box = Panel(.1f) with { HalfSize = new Vector3(.0001f, .0002f, .000244140625f) };
        encoding.Build([box]);
        Assert.That(encoding.AcceptedBoxes, Is.EqualTo(1));
        var x = encoding.BoxPixels[1];
        var yz = encoding.BoxPixels[2];
        Assert.That(new[] { x.B + 256 * x.A, yz.R + 256 * yz.G, yz.B + 256 * yz.A }, Is.EqualTo(new[] { 1, 1, 1 }));
        var size = CMU3DSceneEncoding.Quantize(box).HalfSize;
        Assert.That(size, Is.EqualTo(new Vector3(1f / CMU3DSceneEncoding.HalfSizeScale)));
    }

    [Test]
    public void InvalidDetailStillRejectsItsWholeSource()
    {
        var encoding = new CMU3DSceneEncoding();
        foreach (var invalid in new[] { 0f, -.001f, float.NaN, float.PositiveInfinity, 32f })
        {
            encoding.Build([Panel(.25f), Panel(invalid)]);
            Assert.That(encoding.AcceptedBoxes, Is.Zero);
        }
    }
}
