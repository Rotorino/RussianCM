using System;
using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCrtTelevisionTest : GameTest
{
    [TestCase("CMU3DBlueSignalCRTTV", "CMPen", "CMU3DPen")]
    [TestCase("CMU3DBlueSignalCRTTVNorth", "CMPenClicky", "CMU3DCMPenClickyInheritedMiscCloud")]
    public async Task BosenmoriPaperTrayAndPenRestOnCabinet(string televisionModel, string penPrototype, string penModel)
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
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();

                EntityUid Register(string proto, string modelId, float height)
                {
                    var uid = CEntMan.SpawnAttachedTo(proto, pivot);
                    var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                    scene.CollectSheetContact(uid, CEntMan.GetComponent<SpriteComponent>(uid), model,
                        pivot.Position, 0, model.Parts);
                    offsets[uid] = new(0, 0, height);
                    return uid;
                }

                var pen = Register(penPrototype, penModel, .862f);
                var tray = Register("CMPaperBin5", "CMU3DPaperBin", .862f);
                var television = Register("RMCTelevision", televisionModel, .862f);
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[television].Z, Is.EqualTo(.862f).Within(.00001f));
                Assert.That(offsets[tray].Z, Is.EqualTo(1.58275f).Within(.00001f));
                Assert.That(offsets[pen].Z, Is.EqualTo(1.69475f).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task ScreenFollowsTheStockLayerAcrossFourDirections()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var uid = CEntMan.Spawn("RMCTelevision", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var sprites = Client.System<SpriteSystem>();
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var match = catalog.Resolve("RMCTelevision");
                foreach (var (yaw, direction) in new[] { (0f, 0), (MathF.PI, 1), (MathF.PI/2, 2), (-MathF.PI/2, 3) })
                {
                    var model = catalog.WithDirection(match, yaw)!.Value.Model;
                    Assert.That(model.ReferenceDirection, Is.EqualTo(direction));
                    var pose = model.SpriteStates["security_det"];
                    Assert.That(pose.Frames.Count, Is.EqualTo(8));
                    var elapsed = .01f;
                    for (var frame = 0; frame < pose.Frames.Count; frame++)
                    {
                        sprites.LayerSetAnimationTime((uid, sprite), 0, elapsed);
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var key), Is.True);
                        Assert.That(key, Is.EqualTo($"security_det:{frame}"));
                        Assert.That(parts, Is.SameAs(pose.Frames[frame].Parts));
                        elapsed += pose.Delays[frame];
                    }
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
