using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPaperTrayTest : GameTest
{
    [Test]
    public async Task OffCenterPenRestsOnTrayWhileFloorPenClearsDesk()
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

                EntityUid Register(string prototype, string modelId, float x, float height)
                {
                    var pivot = new EntityCoordinates(grid.Owner, new Vector2(x, .5f));
                    var uid = CEntMan.SpawnAttachedTo(prototype, pivot);
                    var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                    scene.CollectSheetContact(uid, CEntMan.GetComponent<SpriteComponent>(uid), model,
                        pivot.Position, 0, model.Parts);
                    offsets[uid] = new(0, 0, height);
                    return uid;
                }

                Register("CMPaperBin", "CMU3DPaperBin", .5f, .862f);
                var deskPen = Register("CMPen", "CMU3DPen", .54f, .862f);
                var floorPen = Register("CMPen", "CMU3DPen", .52f, 0);
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[deskPen].Z, Is.EqualTo(.974f).Within(.00001f));
                Assert.That(offsets[floorPen].Z, Is.Zero);
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task TrayFollowsItemMapperThroughFillAndRemoval()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var uid = CEntMan.Spawn("CMPaperBin", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var model = catalog.Resolve("CMPaperBin")!.Value.Model;
                appearance.SetData(uid, StorageMapVisuals.InitLayers, new ShowLayerData(["paper_bin1"]));
                foreach (var filled in new[] { false, true, false })
                {
                    appearance.SetData(uid, StorageMapVisuals.LayerChanged,
                        new ShowLayerData(filled ? ["paper_bin1"] : []));
                    appearance.OnChangeData(uid, sprite);
                    var state = filled ? "paper_bin1" : "paper_bin0";
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var key), Is.True);
                    Assert.That(key, Is.EqualTo(state + ":0"));
                    Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames[0].Parts));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
