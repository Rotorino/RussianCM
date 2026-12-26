using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DClanWearTest : GameTest
{
    [TestCase("ShowcaseRobot", true)]
    [TestCase("RMCWallSandstoneTempleRuned", true)]
    [TestCase("ShowcaseRobot", false)]
    public async Task EbonyMaskUsesOnlyItsOwnSupport(string host, bool sharedPivot)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var maps = Client.System<SharedMapSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                scene.BeginSheetContacts();
                var position = new Vector2(.5f, .5f);
                const string owner = "CMUYautjaMaskPred01Ebony";
                var delta = sharedPivot ? 0f : 1f;
                var uid = CEntMan.SpawnAttachedTo(owner, new EntityCoordinates(grid.Owner, position));
                var wall = CEntMan.SpawnAttachedTo(host, new EntityCoordinates(grid.Owner, position + new Vector2(0, delta)));
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var model = catalog.Resolve(owner)!.Value.Model;
                var backing = catalog.Resolve(host)!.Value.Model;
                Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                scene.CollectSheetContact(uid, sprite, model, position, 0, parts);
                scene.CollectSheetContact(wall, CEntMan.GetComponent<SpriteComponent>(wall), backing,
                    position + new Vector2(0, delta), 0, backing.Parts);
                var offsets = new Dictionary<EntityUid, Vector3>();
                var boxes = new List<CMU3DSceneBox>();
                foreach (var part in parts)
                    boxes.Add(new CMU3DSceneBox(new Vector3(position, 0) + (part.Min + part.Max) / 2,
                        (part.Max - part.Min) / 2, 0, Color.White, uid, SurfaceAxis: CMU3DSurfaceAxis.XY));
                scene.PlaceClanPieces(offsets, boxes);
                Assert.That(boxes, Is.Not.Empty);
                foreach (var box in boxes)
                {
                    Assert.That(box.Source, Is.EqualTo(uid));
                    Assert.That(box.SurfaceAxis, Is.EqualTo(sharedPivot ? CMU3DSurfaceAxis.XZ : CMU3DSurfaceAxis.XY));
                    if (!sharedPivot)
                        Assert.That(box.Center.Z, Is.LessThan(.12f));
                    else if (host == "ShowcaseRobot")
                    {
                        Assert.That(box.Center.Y, Is.GreaterThan(position.Y));
                        Assert.That(box.Center.Z, Is.InRange(.343f, .688f));
                    }
                    else
                    {
                        Assert.That(box.Center.Y, Is.LessThan(position.Y - .478f));
                        Assert.That(box.Center.Z, Is.InRange(1.343f, 1.688f));
                    }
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
