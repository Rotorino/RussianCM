using System.Numerics;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Shared.CMU14.ThreeD;
using NUnit.Framework;
using Robust.Shared.Maths;

namespace Content.Tests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DSourceStairTest
{
    [Test]
    public void ShortTreadMeetsTheRecessedFloorAndTheLanding()
    {
        var ramp = new CMU3DElevationRamp
        {
            Tile = new Vector2i(-2, -1),
            Direction = new Vector2i(0, 1),
            Bottom = -.52f, Top = 0, SourcePrototype = "CMUStairsEngineerTempleVerticalMiddle",
            Treads = [new() { Bounds = new Box2(-.5f, -.1f, .5f, .125f), Height = .52f }],
            LandingStrips = [new Box2(0, .625f, 1, 1)],
        };
        var profile = new CMU3DElevationPrototype
        {
            Regions = [new() { Bounds = new Box2(-2, -1, -1, 0), Height = -.52f }],
            Ramps = [ramp],
        };
        var field = new CMU3DElevationField(profile);
        Assert.That(field.Height(new Vector2(-1.5f, -.9f)), Is.EqualTo(-.52f));
        Assert.That(field.Height(new Vector2(-1.5f, -.5f)), Is.Zero);
        Assert.That(field.Height(new Vector2(-1.5f, -.08f)), Is.Zero);
        Assert.That(field.Height(new Vector2(-1.5f, .01f)), Is.Zero);
    }

    [Test]
    public void RotatedTreadSupportsOnlyItsPaintedFootprint()
    {
        var field = new CMU3DElevationField(new CMU3DElevationPrototype
        {
            Ramps = [new()
            {
                Tile = Vector2i.Zero, Direction = new Vector2i(1, 1),
                Bottom = 0, Top = .52f, SourcePrototype = "RMCHybrisaStairsPerspective", TreadYaw = 315,
                Treads = [new() { Bounds = new Box2(-.5f, .25f, .5f, .5f), Height = .52f }],
            }],
        });
        Assert.That(field.Height(new Vector2(.5f, 1.1f)), Is.EqualTo(.52f));
        Assert.That(field.Height(new Vector2(.5f, .4f)), Is.Zero);
    }
}
