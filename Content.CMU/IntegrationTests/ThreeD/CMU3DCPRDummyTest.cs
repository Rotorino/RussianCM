using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Medical.CPR;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCPRDummyTest : GameTest
{
    [Test]
    public async Task DeploymentAndPickupFollowTheVisualizer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            const string proto = "RMCCPRDummy";
            var model = catalog.Resolve(proto)!.Value.Model;
            var uid = CEntMan.Spawn(proto, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var deployed in new[] { false, true, false })
                {
                    appearance.SetData(uid, CPRDummyVisuals.Deployed, deployed);
                    appearance.OnChangeData(uid, sprite);
                    var key = deployed ? "cpr_dummy_deployed" : "cpr_dummy";
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(model.SpriteStates[key].Frames[0].Parts));
                }
                Client.System<SpriteSystem>().LayerSetColor((uid, sprite), 0, Color.Red);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [TestCase(false)]
    [TestCase(true)]
    public async Task PackedTrainingTable(bool mixed)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var maps = Client.System<SharedMapSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var point = new Vector2(.5f, .5f);
                var offsets = new Dictionary<EntityUid, Vector3>();
                var ids = new List<EntityUid>();
                scene.BeginSheetContacts();
                const string dummy = "RMCCPRDummy";
                const string box = "RMCBoxBodyBag";
                var owners = mixed ? new[] { dummy, "RMCSprayBottleSpaceCleaner", box, box, box }
                    : new[] { dummy, dummy, dummy };
                foreach (var owner in owners)
                {
                    var uid = CEntMan.SpawnAttachedTo(owner, new EntityCoordinates(grid.Owner, point));
                    var model = catalog.Resolve(owner)!.Value.Model;
                    scene.CollectSheetContact(uid, CEntMan.GetComponent<SpriteComponent>(uid), model, point, 0, model.Parts);
                    offsets[uid] = new(0, 0, .862f);
                    ids.Add(uid);
                }
                scene.PlaceSheetPiles(offsets);
                if (mixed)
                {
                    Assert.That(offsets[ids[0]].X, Is.EqualTo(-.25f));
                    Assert.That(offsets[ids[1]].Y, Is.EqualTo(-.25f));
                }
                var first = mixed ? 2 : 0;
                for (var i = 0; i < 3; i++)
                {
                    var p = offsets[ids[first + i]];
                    Assert.That(p.Z, Is.EqualTo(.862f + i * (mixed ? .28825f : .144f)).Within(.00001));
                    Assert.That(p.X, Is.EqualTo(mixed ? .21875f : 0));
                }
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }
}
