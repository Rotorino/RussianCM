using System.Numerics;
using Content.Client.CMU14.ThreeD.Scene;
using NUnit.Framework;
using Robust.Shared.GameObjects;
using Robust.Shared.Maths;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPlantBedTest
{
    [TestCase(true, 67, true)]
    [TestCase(true, 66, false)]
    [TestCase(false, 67, false)]
    public void FitRequiresSameGridAndCapacity(bool sameGrid, int limit, bool fitted)
    {
        var contact = new CMU3DPlanterContact();
        var pot = new EntityUid(9);
        var plant = new EntityUid(10);
        var grid = new EntityUid(1);
        var boxes = new List<CMU3DSceneBox>();
        contact.TrackFlowerBed(pot, grid, "CMU3DPlanetRMCPlanterBox", Vector2.Zero, 0);
        contact.TrackFlowerBed(plant, sameGrid ? grid : new EntityUid(2), "CMU3DFlowersy1", Vector2.Zero, 0);
        for (var i = 0; i < 64; i++)
        {
            var height = i / 8 is 0 or 7 || i % 8 is 0 or 7 ? .13f : .05f;
            boxes.Add(new CMU3DSceneBox(new Vector3(0, 0, height / 2),
                new Vector3(.0625f, .0625f, height / 2), 0, Color.White, pot));
        }
        boxes.Add(new CMU3DSceneBox(new Vector3(0, 0, .013f), new Vector3(.5f, .5f, .001f),
            0, Color.White, plant, SurfaceIndex: 33611));
        boxes.Add(new CMU3DSceneBox(new Vector3(.42f, 0, .06f), new Vector3(.01f, .01f, .06f),
            0, Color.White, plant));

        contact.Fit(boxes, limit);
        Assert.That(boxes.Count, Is.EqualTo(fitted ? 67 : 66));
        Assert.That(boxes[64].SurfaceIndex, Is.EqualTo(fitted ? 54401 : 33611));
        Assert.That(boxes[64].Center.Z, Is.EqualTo(fitted ? .063f : .013f).Within(.00001f));
        Assert.That(boxes[65].Center.Z, Is.EqualTo(fitted ? .19f : .06f).Within(.00001f));
        if (!fitted)
            return;
        Assert.That(boxes[66].Center.Z, Is.EqualTo(.143f).Within(.00001f));
        Assert.That(boxes[66].SurfaceIndex, Is.EqualTo(54402));
    }
}
