using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.Lighting.Configuration;
using NUnit.Framework;
using Robust.Shared.GameObjects;
using static Content.Client.CMU14.Lighting.CinematicContactRenderer;
using Edge = Content.Client.CMU14.Lighting.CinematicLightingGeometry.Edge;

namespace Content.Tests.Client.CMU14.Lighting;

[TestFixture]
public sealed class CinematicLightingLightIndexTest
{
    private static LampShape Shape(Vector2 position, float radius = 3f) =>
        new(position, position, radius, 1f, Vector2.Zero, Vector2.UnitX, 0.5f, new Vector2(0.5f, 0.05f));

    [Test]
    public void CameraReorderOnlyRemapsFrameIndices()
    {
        var index = new ShadowLightIndex();
        var left = new EntityUid(1);
        var right = new EntityUid(2);
        index.Prune();
        index.Update(left, 0, Shape(-Vector2.UnitX), []);
        index.Update(right, 1, Shape(Vector2.UnitX), []);
        index.Finish();
        var original = index.Nearby(Vector2.Zero);
        var bits = original;
        var a = ShadowLightIndex.Take(ref bits);
        var b = ShadowLightIndex.Take(ref bits);

        index.Retain(right);
        index.Retain(left);
        index.Prune();
        index.Update(right, 0, Shape(Vector2.UnitX), []);
        index.Update(left, 1, Shape(-Vector2.UnitX), []);
        index.Finish();
        Assert.That(index.Nearby(Vector2.Zero), Is.EqualTo(original));
        Assert.That(index.Changed, Is.Zero);
        Assert.That(index[a].Frame, Is.EqualTo(1));
        Assert.That(index[b].Frame, Is.Zero);
    }

    [Test]
    public void MovingLampLeavesOldCellsAndTestsExactRangeAcrossNegativeBins()
    {
        var index = new ShadowLightIndex();
        var id = new EntityUid(1);
        var center = new Vector2(-4.1f, -8f);
        index.Prune();
        index.Update(id, 0, Shape(center, 2), []);
        index.Finish();
        var original = index.Nearby(center);
        Assert.That(original, Is.Not.Zero);
        Assert.That(index.Nearby(center + new Vector2(1.99f, 0)), Is.EqualTo(original));
        Assert.That(index.Nearby(center + new Vector2(1.8f, 1.8f)), Is.Zero);

        index.Retain(id);
        index.Prune();
        index.Update(id, 0, Shape(Vector2.Zero, 1), []);
        index.Finish();
        Assert.That(index.Nearby(center), Is.Zero);
        Assert.That(index.Nearby(Vector2.Zero), Is.EqualTo(original));
        Assert.That(index.Nearby(Vector2.UnitX), Is.Zero);
        Assert.That(index.Changed, Is.EqualTo(original));
    }

    [Test]
    public void OnlyTheAffectedLampTracksMutableLocalEdgesAndPower()
    {
        var index = new ShadowLightIndex();
        var near = new EntityUid(1);
        var far = new EntityUid(2);
        var edges = new List<Edge>();
        var position = new Vector2(20, 0);
        void Frame(float power)
        {
            index.Retain(near);
            index.Retain(far);
            index.Prune();
            index.Update(near, 0, Shape(Vector2.Zero) with { Power = power }, edges);
            index.Update(far, 1, Shape(position), []);
            index.Finish();
        }
        Frame(1f);
        var local = index.Nearby(Vector2.Zero);
        edges.Add(new Edge(Vector2.Zero, Vector2.UnitX));
        Frame(1f);
        Assert.That(index.Changed, Is.EqualTo(local));
        Assert.That(index.Changed & index.Nearby(position), Is.Zero);
        Frame(1f);
        Assert.That(index.Changed, Is.Zero);
        edges[0] = new Edge(Vector2.Zero, Vector2.UnitY);
        Frame(1f);
        Assert.That(index.Changed, Is.EqualTo(local));
        Frame(0.5f);
        Assert.That(index.Changed, Is.EqualTo(local));
    }

    [Test]
    public void FullBudgetReusesDepartedSlotsWithoutAcceptingStaleProjections()
    {
        var index = new ShadowLightIndex();
        var count = CinematicLightingQuality.For(4).Sources;
        Assert.That(count, Is.LessThanOrEqualTo(64));
        for (var pass = 0; pass < 2; pass++)
        {
            index.Prune();
            for (var i = 0; i < count; i++)
                index.Update(new EntityUid(1 + pass * count + i), i, Shape(Vector2.Zero), []);
            index.Finish();
            var nearby = index.Nearby(Vector2.Zero);
            Assert.That(BitOperations.PopCount(nearby), Is.EqualTo(count));
            Assert.That(index.Changed, Is.EqualTo(nearby));
        }
        index.Prune();
        index.Finish();
        Assert.That(index.Nearby(Vector2.Zero), Is.Zero);
    }
}
