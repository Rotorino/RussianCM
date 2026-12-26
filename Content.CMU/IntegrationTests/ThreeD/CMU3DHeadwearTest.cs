using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Foldable;
using Robust.Client.GameObjects;
using Robust.Shared.Maths;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHeadwearTest : GameTest
{
    [TestCase(false, "icon")]
    [TestCase(true, "icon_flipped")]
    public async Task OfficerCapUsesBothSourceStates(bool folded, string state)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            const string proto = "CMHeadCapOfficer";
            var maps = Client.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var uid = CEntMan.SpawnAttachedTo(proto, new EntityCoordinates(grid.Owner, new Vector2(.5f,.5f)));
                var fold = CEntMan.GetComponent<FoldableComponent>(uid);
                Client.System<FoldableSystem>().SetFolded(uid, fold, folded);
                var model = catalog.WithFoldState(catalog.Resolve(proto), fold.IsFolded)!.Value.Model;
                Assert.That(model.ReferenceState, Is.EqualTo(state));
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase(false)]
    [TestCase(true)]
    public void GroundItemFitsBelowBranches(bool obstructed)
    {
        static CMU3DSceneBox Box(float z, float radius, float halfHeight) =>
            new(new Vector3(0, 0, z), new Vector3(radius, radius, halfHeight), 0, Color.White);
        var parts = new List<CMU3DSceneBox> { Box(.0155f, .05f, .0155f) };
        var peers = new List<(string, CMU3DSceneBox)>
        {
            ("CMU3DPlanetSavedStrataGrassSouthWest", Box(.0115f, .5f, .0005f)),
            ("CMU3DPlanetCemeteryTreeRoots", Box(1.625f, .5f, .09375f))
        };
        if (obstructed)
            peers.Add(("CMU3DPlanetRMCGravestone1", Box(.25f, .1f, .25f)));
        CMU3DLiveSceneSystem.FitHeadwear(parts, [0], Vector2.Zero, peers);
        Assert.That(parts[0].Center.Z, Is.EqualTo(.0295f).Within(.00001f));
        Assert.That(parts[0].Center.Y, Is.Zero);
        Assert.That(parts[0].Center.X, Is.EqualTo(obstructed ? -.15625f : 0f).Within(.00001f));
    }

    [Test]
    public void CrownRestsOnPegAndHemClearsGrain()
    {
        static CMU3DSceneBox Box(float x, float z, float radius, float height) =>
            new(new Vector3(x, 0, z), new Vector3(radius, radius, height), 0, Color.White);
        var parts = new List<CMU3DSceneBox> { Box(0,.05f,.1f,.05f) };
        CMU3DLiveSceneSystem.FitHeadwear(parts, [0], Vector2.Zero,
            [("CMU3DWoodenCoatStand", Box(0,1,.05f,.75f))]);
        Assert.That(parts[0].Center.Z, Is.EqualTo(1.802f).Within(.00001));
        parts[0] = Box(0,.05f,.1f,.05f);
        parts.Add(Box(.125f,.05f,.025f,.05f));
        CMU3DLiveSceneSystem.FitHeadwear(parts, [0,1], Vector2.Zero,
            [("CMU3DSteelTable", Box(0,.43f,.5f,.43f)), ("CMU3DSteelTable", Box(.125f,.8615f,.015f,.0015f))]);
        Assert.That(parts[0].Center.Z, Is.EqualTo(.912f).Within(.00001));
        Assert.That(parts[1].Center.Z - parts[1].HalfSize.Z, Is.EqualTo(.865f).Within(.00001));
        Assert.That(parts[1].Center.Z + parts[1].HalfSize.Z, Is.EqualTo(.962f).Within(.00001));
    }

    [Test]
    public void DeskFlagClearsObstacleWithoutTrimmingTheFoot()
    {
        List<CMU3DSceneBox> parts =
        [
            new(new Vector3(0,0,.893f), new Vector3(.06f,.048f,.031f), 0, Color.White),
            new(new Vector3(.09f,0,1.275f), new Vector3(.06f,.006f,.175f), 0, Color.White),
        ];
        CMU3DLiveSceneSystem.FitHeadwear(parts, [0,1], Vector2.Zero,
        [
            ("CMU3DSteelTable", new(Vector3.UnitZ * .43f, new Vector3(.5f,.5f,.43f), 0, Color.White)),
            ("box", new(new Vector3(.11f,0,.906f), new Vector3(.07f,.1f,.044f), 0, Color.White)),
        ], rigid: true);
        Assert.That(parts[0].Center.X, Is.EqualTo(-1f / 32));
        Assert.That(parts[0].HalfSize.Z, Is.EqualTo(.031f));
        Assert.That(parts[1].Center.Z, Is.EqualTo(1.275f).Within(.00001));
    }
}
