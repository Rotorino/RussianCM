using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPlasticFlapTest : GameTest
{
    [TestCase("PlasticFlapsClear")]
    [TestCase("PlasticFlapsAirtightClear")]
    [TestCase("PlasticFlapsAirtightOpaque")]
    public async Task CurtainUsesVisibleArtAndClearsRotatedBelt(string prototype)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var map = CEntMan.System<SharedMapSystem>().CreateMap(out var mapId);
            try
            {
                var pivot = new Vector2(-143.5f, -108.5f);
                var coordinates = new MapCoordinates(pivot, mapId);
                var curtain = CEntMan.Spawn(prototype, coordinates);
                var belt = CEntMan.Spawn("ConveyorBelt", coordinates);
                var sprite = CEntMan.GetComponent<SpriteComponent>(curtain);
                var beltSprite = CEntMan.GetComponent<SpriteComponent>(belt);
                var support = catalog.Resolve("ConveyorBelt")!.Value.Model;
                foreach (var turn in new[] { 0, 1, 2, 3 })
                {
                    var pose = catalog.WithDirection(catalog.Resolve(prototype), turn * MathF.PI / 2)!.Value.Model;
                    Assert.That(scene.TrySpriteParts(sprite, pose, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(pose.SpriteStates["plasticflaps"].Frames.Single().Parts));
                    Assert.That(parts.Any(p => p.Color.A < 1), Is.True);
                    if (turn != 0)
                        continue;

                    foreach (var (yaw, height) in new[] { (0f, .162f), (MathF.PI / 2, .152f) })
                    {
                        scene.BeginSheetContacts();
                        scene.CollectSheetContact(curtain, sprite, pose, pivot, 0, parts);
                        scene.CollectSheetContact(belt, beltSprite, support, pivot, yaw, support.Parts);
                        var offsets = new Dictionary<EntityUid, Vector3>();
                        scene.PlaceSheetPiles(offsets);
                        Assert.That(offsets[curtain].Z, Is.EqualTo(height).Within(.00001f));
                        Assert.That(offsets[curtain].X, Is.Zero);
                        Assert.That(offsets[curtain].Y, Is.Zero);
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
