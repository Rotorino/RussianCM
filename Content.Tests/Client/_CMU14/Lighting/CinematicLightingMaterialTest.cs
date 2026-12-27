using System.Collections.Generic;
using System.Numerics;
using NUnit.Framework;
using Robust.Client.Graphics;
using Robust.Shared.GameObjects;
using Robust.Shared.Maths;
using static Content.Client.CMU14.Lighting.CinematicMaterialRenderer;

namespace Content.Tests.Client.CMU14.Lighting;

[TestFixture]
public sealed class CinematicLightingMaterialTest
{
    [Test]
    public void MatchingTilesBatchWithoutBridgingOpeningsOrMaterialEdges()
    {
        var runs = new List<WorldRect>();
        AppendTile(runs, 0, new Box2(-2, -3, -1, -2), Color.White);
        AppendTile(runs, 0, new Box2(-2, -2, -1, -1), Color.White);
        AppendTile(runs, 0, new Box2(-2, 0, -1, 1), Color.White);
        AppendTile(runs, 0, new Box2(-2, 1, -1, 2), Color.Black);
        AppendTile(runs, 0, new Box2(-1, 2, 0, 3), Color.Black);
        AppendTile(runs, runs.Count, new Box2(-1, 3, 0, 4), Color.Black);

        Assert.That(runs, Is.EqualTo(new[]
        {
            new WorldRect(new Box2(-2, -3, -1, -1), Color.White),
            new WorldRect(new Box2(-2, 0, -1, 1), Color.White),
            new WorldRect(new Box2(-2, 1, -1, 2), Color.Black),
            new WorldRect(new Box2(-1, 2, 0, 3), Color.Black),
            new WorldRect(new Box2(-1, 3, 0, 4), Color.Black),
        }));
    }

    [Test]
    public void StaticMaskRejectsChangedViewFloorOrWetness()
    {
        var frame = new MaskFrame(new EntityUid(1), new EntityUid(2), Matrix3x2.Identity);
        var moved = frame with { Transform = Matrix3x2.CreateTranslation(0.01f, 0) };
        var other = frame with { Grid = new EntityUid(3) };
        var floor = new WorldRect(new Box2(0, 0, 1, 3), Color.White);
        var wet = floor with { Color = new Color(1f, 0.99f, 1f) };
        var broken = floor with { Rect = new Box2(0, 1, 1, 3) };
        Assert.Multiple(() =>
        {
            Assert.That(frame.Matches(frame, [floor], [floor]), Is.True);
            Assert.That(moved.Matches(frame, [floor], [floor]), Is.False);
            Assert.That(other.Matches(frame, [floor], [floor]), Is.False);
            Assert.That(frame.Matches(frame, [wet], [floor]), Is.False);
            Assert.That(frame.Matches(frame, [broken], [floor]), Is.False);
            Assert.That(frame.Matches(frame, [], [floor]), Is.False);
        });
    }
}
