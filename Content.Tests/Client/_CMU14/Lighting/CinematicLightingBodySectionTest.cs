using System;
using System.Numerics;
using Content.Client.CMU14.Lighting;
using NUnit.Framework;

namespace Content.Tests.Client.CMU14.Lighting;

[TestFixture]
public sealed class CinematicLightingBodySectionTest
{
    // A prone, mirrored or scaled character should still put its helmet in the
    // head band and its boots in the leg band, independently of the atlas slot.
    [TestCase(0f, 1f, 32f, 0)]
    [TestCase(90f, 1.5f, 24f, 129)]
    [TestCase(-90f, 0.7f, 32f, 259)]
    [TestCase(35f, -1.2f, 16f, 126)]
    public void BodySectionsFollowTheCurrentFrame(float degrees, float scale, float pixelsPerUnit, int slot)
    {
        var transform = Matrix3x2.CreateScale(1f, scale) * Matrix3x2.CreateRotation(degrees * MathF.PI / 180f);
        var origin = CinematicContactRenderer.CellCenter(slot);
        var axis = CinematicContactRenderer.BodyAxis(transform, pixelsPerUnit, origin);

        float BodyPosition(float x, float y)
        {
            var pixel = origin + Vector2.TransformNormal(new Vector2(x, y), transform) * pixelsPerUnit;
            return Vector3.Dot(axis, new Vector3(pixel, 1f));
        }

        Assert.That(BodyPosition(0f, -0.42f), Is.InRange(0f, 0.1f));
        Assert.That(BodyPosition(0f, 0.1f), Is.InRange(0.47f, 0.70f));
        Assert.That(BodyPosition(0f, 0.4f), Is.InRange(0.80f, 1f));
        Assert.That(BodyPosition(-0.35f, 0.18f), Is.EqualTo(BodyPosition(0.35f, 0.18f)).Within(0.0001f));
    }
}
