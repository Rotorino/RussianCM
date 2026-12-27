using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DStockBoardsTest : GameTest
{
    [Test]
    public async Task DurathreadRestsOnPlanksAtSavedSpacing()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var maps = Client.System<SharedMapSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                maps.SetTile(grid, Vector2i.Zero, new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();

                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
                var timber = new Vector2(.5f, .7f);
                var fabric = timber + new Vector2(.09027f, -.402778f);
                EntityUid Add(string owner, Vector2 position, string pose)
                {
                    var uid = CEntMan.SpawnAttachedTo(owner, new EntityCoordinates(grid.Owner, position));
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    var model = catalog.Resolve(owner)!.Value.Model;
                    var parts = model.SpriteStates[pose].Frames.Single().Parts;
                    scene.CollectSheetContact(uid, sprite, model, position, 0, parts);
                    offsets[uid] = new Vector3(0, 0, .837f);
                    return uid;
                }
                var upper = Add("MaterialDurathread", fabric, "durathread_3");
                var lower = Add("MaterialWoodPlank", timber, "wood_3");
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[lower].Z, Is.EqualTo(.837f).Within(.00001f));
                Assert.That(offsets[upper].X, Is.Zero);
                Assert.That(offsets[upper].Y, Is.Zero);
                Assert.That(offsets[upper].Z, Is.EqualTo(1.017f).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [TestCase("MaterialWoodPlank", "wood_3")]
    public async Task MaterialsFollowInitializedStackLayer(string prototype, string authored)
    {
        var map = await Pair.CreateTestMap();
        EntityUid uid = default;
        NetEntity net = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                uid = SEntMan.SpawnAttachedTo(prototype, map.GridCoords);
                net = SEntMan.GetNetEntity(uid);
                Server.System<PvsOverrideSystem>().AddSessionOverride(uid, ServerSession!);
            });
            await Pair.RunTicksSync(15);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapSupply" + prototype);
                var sprite = CEntMan.GetComponent<SpriteComponent>(CEntMan.GetEntity(net));
                var state = sprite.AllLayers.Single(layer => layer.Visible).RsiState.Name!;
                TestContext.Out.WriteLine($"{prototype} initialized as {state}");
                Assert.That(state, Is.EqualTo(authored));
                var scene = Client.System<CMU3DLiveSceneSystem>();
                Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames.Single().Parts));
            });
        }
        finally
        {
            if (uid.IsValid())
                await Server.WaitPost(() => SEntMan.DeleteEntity(uid));
        }
    }
}
