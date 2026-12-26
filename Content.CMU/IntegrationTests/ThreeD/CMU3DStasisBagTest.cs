using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Foldable;
using Content.Shared.Storage.EntitySystems;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Components;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DStasisBagTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task AmbulanceBagAndBedKeepTheirInitializedLayers()
    {
        EntityUid root = default;
        var entities = new Dictionary<int, NetEntity>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                var options = DeserializationOptions.Default with { InitializeMaps = true, StoreYamlUids = true };
                var path = new ResPath("/Maps/CMU14/Vehicles/Interiors/Ambulance.yml");
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(path, out var map, out _, options), Is.True);
                root = map!.Value.Owner;
                var query = SEntMan.AllEntityQueryEnumerator<YamlUidComponent, TransformComponent>();
                while (query.MoveNext(out var uid, out var saved, out var transform))
                {
                    if (transform.MapUid != root || saved.Uid is not (29 or 30))
                        continue;
                    Server.System<PvsOverrideSystem>().AddSessionOverride(uid, ServerSession!);
                    entities.Add(saved.Uid, SEntMan.GetNetEntity(uid));
                }
                Assert.That(entities.Count, Is.EqualTo(2));
            });
            await Pair.RunTicksSync(15);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                var bag = CEntMan.GetEntity(entities[30]);
                var bed = CEntMan.GetEntity(entities[29]);
                var transform = CEntMan.GetComponent<TransformComponent>(bag);
                Assert.That(transform.ParentUid, Is.EqualTo(bed));
                Assert.That(transform.LocalPosition.Y, Is.EqualTo(.15f).Within(.00001f));
                Assert.That(transform.LocalPosition.X, Is.EqualTo(0).Within(.00001f));
                var bagSprite = CEntMan.GetComponent<SpriteComponent>(bag);
                var bedSprite = CEntMan.GetComponent<SpriteComponent>(bed);
                static string?[] Visible(SpriteComponent sprite) => sprite.AllLayers
                    .Where(l => l.Visible && l.RsiState.IsValid).Select(l => l.RsiState.Name).ToArray();
                Assert.That(Visible(bagSprite), Is.EqualTo(new[] { "bodybag_closed", "bodybag_open" }));
                Assert.That(Visible(bedSprite), Is.EqualTo(new[] { "surgical_down", "surgical_up" }));
                Assert.That(bagSprite.DrawDepth, Is.EqualTo(bedSprite.DrawDepth));
                using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
                var bagModel = CMU3DLiveSceneSystem.MedicalStoragePose(catalog, bagSprite,
                    catalog.Resolve("CMStasisBag")!.Value)!.Value.Model;
                var bedModel = CMU3DLiveSceneSystem.MedicalStoragePose(catalog, bedSprite,
                    catalog.Resolve("CMPortableSurgicalBed")!.Value)!.Value.Model;
                Assert.That(bagModel.ID, Is.EqualTo("CMU3DMapStasisBagOpen"));
                Assert.That(bedModel.ID, Is.EqualTo("CMU3DMapOccupiedSurgicalBed"));
                var surfaces = new List<CMU3DSceneSurface>();
                CMU3DScenePlacement.CollectSurfaces(bedModel, bed, Vector2.Zero, 0, surfaces);
                Assert.That(CMU3DScenePlacement.Offset(bagModel, bag, transform.LocalPosition, surfaces),
                    Is.EqualTo(.337f).Within(.00001f));
            });
        }
        finally
        {
            if (root.IsValid())
                await Server.WaitPost(() => SEntMan.DeleteEntity(root));
        }
    }

    [Test]
    public async Task RiptideFoldedBagsStackOverPaperBin()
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
                var pivot = new Vector2(.5f);
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();
                EntityUid Add(string prototype, string modelId)
                {
                    var uid = CEntMan.SpawnAttachedTo(prototype, new EntityCoordinates(grid.Owner, pivot));
                    var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                    scene.CollectSheetContact(uid, CEntMan.GetComponent<SpriteComponent>(uid), model,
                        pivot, 0, model.Parts);
                    offsets[uid] = new(0, 0, .862f);
                    return uid;
                }

                var first = Add("CMStasisBagFolded", "CMU3DInteriorCMStasisBagFolded");
                var second = Add("CMStasisBagFolded", "CMU3DInteriorCMStasisBagFolded");
                var bin = Add("CMPaperBin10", "CMU3DPaperBin");
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[bin].Z, Is.EqualTo(.862f).Within(.00001f));
                Assert.That(offsets[first].Z, Is.EqualTo(.974f).Within(.00001f));
                Assert.That(offsets[second].Z, Is.EqualTo(1.099f).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task FoldedBagFollowsStockCoverAndOpenDoor()
    {
        const string prototype = "CMStasisBagFolded";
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
            await Check(true, "CMU3DInteriorCMStasisBagFolded");
            await Server.WaitPost(() => Server.System<FoldableSystem>()
                .SetFolded(uid, SEntMan.GetComponent<FoldableComponent>(uid), false));
            await Check(false, "CMU3DInteriorCMStasisBag");
            await Server.WaitPost(() => Server.System<SharedEntityStorageSystem>().OpenStorage(uid));
            await Check(false, "CMU3DMapStasisBagOpen");
        }
        finally
        {
            if (uid.IsValid())
                await Server.WaitPost(() => SEntMan.DeleteEntity(uid));
        }

        async Task Check(bool folded, string expectedModel)
        {
            await Pair.RunTicksSync(15);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
                var entity = CEntMan.GetEntity(net);
                var state = CEntMan.GetComponent<FoldableComponent>(entity);
                Assert.That(state.IsFolded, Is.EqualTo(folded));
                var match = catalog.WithFoldState(catalog.Resolve(prototype), state.IsFolded)!.Value;
                Assert.That(match.Exact, Is.True);
                var sprite = CEntMan.GetComponent<SpriteComponent>(entity);
                Assert.That(CMU3DLiveSceneSystem.MedicalStoragePose(catalog, sprite, match)?.Model.ID,
                    Is.EqualTo(expectedModel));
            });
        }
    }
}
