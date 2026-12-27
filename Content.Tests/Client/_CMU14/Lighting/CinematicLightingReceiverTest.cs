using System;
using System.Numerics;
using Content.Client.CMU14.Lighting;
using NUnit.Framework;
using Robust.Shared.Maths;

namespace Content.Tests.Client.CMU14.Lighting;

[TestFixture]
public sealed class CinematicLightingReceiverTest
{
    [TestCase(0, 1)]
    [TestCase(127, 128)]
    [TestCase(128, 129)]
    [TestCase(254, 255)]
    [TestCase(255, 256)]
    [TestCase(256, 257)]
    [TestCase(511, 512)]
    [TestCase(65534, 65535)]
    [TestCase(65535, 1)]
    [TestCase(65536, 2)]
    public void ReceiverBytesPreserveTheGlobalIdAcrossPagesAndReserveZeroForTheFloor(int slot, int expected)
    {
        var vertex = CinematicContactRenderer.ReceiverVertex(slot, 1.75f, 1.33f);
        var decoded = MathF.Round(vertex.R * 255f) + MathF.Round(vertex.B * 255f) * 256f;
        Assert.That(decoded, Is.EqualTo(expected));
        Assert.That(decoded, Is.EqualTo(CinematicContactRenderer.ReceiverId(slot)));
        Assert.That(vertex.G * 4f, Is.EqualTo(1.75f));
        Assert.That(vertex.A, Is.EqualTo(1.33f), "The height ramp must be clipped after interpolation.");
    }

    [TestCase(0)]
    [TestCase(37)]
    [TestCase(90)]
    public void ReceiverGridSnapsToNearestPixelWithRotationAndUnequalScale(int degrees)
    {
        var grid = new Vector2(5.23f, -2.77f);
        var view = new Vector2(3.17f, -1.61f);
        var rotation = Angle.FromDegrees(degrees);
        var size = new Vector2(641f, 483f);
        var offset = CinematicContactRenderer.ReceiverGridOffset(grid, view, rotation, new Vector2(0.5f, 1.25f), size);

        Vector2 Project(Vector2 world) =>
            rotation.RotateVec(world - view) * new Vector2(16f, -40f) + size * 0.5f;

        Assert.That(Vector2.Distance(Project(grid + offset), Project(grid).Rounded()), Is.LessThan(0.0001f));
    }

    [Test]
    public void ReceiverGridHalfPixelsMatchClydeRounding()
    {
        // Both axes are exactly halfway between pixels. The closest even
        // screen coordinates are (320, 242), with Y pointing down.
        var offset = CinematicContactRenderer.ReceiverGridOffset(Vector2.Zero, Vector2.Zero, Angle.Zero,
            Vector2.One, new Vector2(641f, 483f));
        Assert.That(offset, Is.EqualTo(new Vector2(-1f / 64f, -1f / 64f)));
    }
}
