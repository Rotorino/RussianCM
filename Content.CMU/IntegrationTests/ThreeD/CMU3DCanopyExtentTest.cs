using System.Numerics;
using Content.Client.CMU14.ThreeD.Scene;
using NUnit.Framework;
using Robust.Shared.GameObjects;
using Robust.Shared.Maths;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCanopyExtentTest
{
    [Test]
    public void OuterCrownKeepsTrunkAndCanBePicked()
    {
        var scene = new CMU3DSceneEncoding(true);
        var compact = new CMU3DSceneEncoding();
        var trunk = new CMU3DSceneBox(Vector3.Zero, new Vector3(.125f), 0, Color.White, new EntityUid(9));
        foreach (var axis in new[] { Vector3.UnitX, Vector3.UnitY })
        foreach (var position in new[] { -32f, -31.5f, 31.5f, 32767f / 1024 })
        {
            var direction = axis * MathF.Sign(position);
            var basePart = trunk with { Center = direction * 30 };
            var crown = trunk with { Center = axis * position + Vector3.UnitZ * 4 };
            scene.Build([basePart, crown]);
            Assert.That(scene.AcceptedBoxes, Is.EqualTo(2));
            Assert.That(scene.Boxes[1].Center, Is.EqualTo(crown.Center));
            Assert.That(scene.TryPick(crown.Center - direction, direction, out var hit), Is.True);
            Assert.That(hit.Source, Is.EqualTo(trunk.Source));
            Assert.That(hit.BoxIndex, Is.EqualTo(1));
            compact.Build([trunk, crown]);
            Assert.That(compact.AcceptedBoxes, Is.Zero);
        }
    }

    [Test]
    public void OutOfRangeCrownRejectsOnlyItsOwnSource()
    {
        var scene = new CMU3DSceneEncoding(true);
        var trunk = new CMU3DSceneBox(Vector3.Zero, new Vector3(.125f), 0, Color.White, new EntityUid(9));
        var neighbor = trunk with { Source = new EntityUid(10) };
        foreach (var axis in new[] { Vector3.UnitX, Vector3.UnitY })
        foreach (var position in new[] { -32769f / 1024, 32f, float.NaN, float.PositiveInfinity })
        {
            scene.Build([trunk, neighbor, trunk with { Center = axis * position }]);
            Assert.That(scene.AcceptedBoxes, Is.EqualTo(1));
            Assert.That(scene.Boxes[0].Source, Is.EqualTo(neighbor.Source));
            Assert.That(scene.OmittedBoxes, Is.EqualTo(2));
        }
    }
}
