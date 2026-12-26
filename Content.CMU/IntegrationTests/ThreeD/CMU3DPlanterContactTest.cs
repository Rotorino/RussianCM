using System.Numerics;
using Content.Client.CMU14.ThreeD.Scene;
using NUnit.Framework;
using Robust.Shared.GameObjects;
using Robust.Shared.Maths;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPlanterContactTest
{
    private static readonly EntityUid Bed = new(9);
    private static readonly EntityUid Rail = new(10);
    private static readonly EntityUid Window = new(11);
    private static readonly EntityUid Plant = new(12);

    // Use the same number of textured sections and the same seam as the concrete planter.
    private static List<CMU3DSceneBox> Garden()
    {
        var boxes = new List<CMU3DSceneBox>();
        for (var i = 0; i < 21; i++)
        {
            var front = i < 7;
            var y = front ? -.28125f : .625f;
            var depth = front ? .21875f : .6875f;
            boxes.Add(new CMU3DSceneBox(new Vector3((i % 7 - 3) * .125f, y, .25f),
                new Vector3(.0625f, depth, .25f), 0, Color.White, Bed, SurfaceIndex: (ushort) (36660 + i)));
        }
        boxes.Add(new CMU3DSceneBox(new Vector3(0, -.45f, .2f), new Vector3(.5f, .1f, .2f), 0, Color.White, Rail));
        boxes.Add(new CMU3DSceneBox(new Vector3(0, 1, .5f), new Vector3(.5f, .2f, .5f), 0, Color.White, Window));
        boxes.Add(new CMU3DSceneBox(new Vector3(0, 0, .25f), new Vector3(.1f, .1f, .25f), 0, Color.White, Plant));
        return boxes;
    }

    private static CMU3DPlanterContact SetupContacts(float offset)
    {
        var system = new CMU3DPlanterContact();
        system.Add(Bed, "CMU3DConcretePlanter", Vector2.Zero, 0);
        system.Add(Window, "CMU3DColonyGlazingSolarisReinforced", new Vector2(offset, 1), 0);
        system.Add(Rail, "CMU3DPlatformEdge", new Vector2(offset, 0), 0);
        system.Add(Plant, "CMU3DPottedPlant10", new Vector2(offset, 0), 0);
        return system;
    }

    [Test]
    public void BothEndsClearTheNeighborsAndThePlantSitsOnTop()
    {
        var boxes = Garden();
        var original = boxes.ToArray();
        SetupContacts(0).Fit(boxes, boxes.Count);
        Assert.That(boxes.Count, Is.EqualTo(original.Length));
        for (var i = 0; i < 21; i++)
        {
            var b = boxes[i];
            Assert.That(b.Source, Is.EqualTo(Bed));
            Assert.That(b.SurfaceIndex, Is.EqualTo(original[i].SurfaceIndex));
            Assert.That(b.Center.X, Is.EqualTo(original[i].Center.X));
            Assert.That(b.Center.Z, Is.EqualTo(original[i].Center.Z));
            Assert.That(b.HalfSize.Y, Is.Positive);
            Assert.That(b.Center.Y - b.HalfSize.Y, Is.GreaterThan(-.35f));
            Assert.That(b.Center.Y + b.HalfSize.Y, Is.LessThan(.8f));
        }
        Assert.That(boxes[21], Is.EqualTo(original[21]));
        Assert.That(boxes[22], Is.EqualTo(original[22]));
        Assert.That(boxes[23].Center.Z - boxes[23].HalfSize.Z, Is.EqualTo(.502f).Within(.00001f));
    }

    [Test]
    public void NeighboringColumnLeavesTheGardenUnchanged()
    {
        var boxes = Garden();
        var original = boxes.ToArray();
        SetupContacts(1).Fit(boxes, boxes.Count);
        Assert.That(boxes, Is.EqualTo(original));
    }
}
