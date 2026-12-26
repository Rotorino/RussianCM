using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DSpyCameraTerminalTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [TestCase("CMUMonitorCameraColonyWEYUSpy")]
    [TestCase("CMUMonitorCameraColonyGovforSpy")]
    public async Task CameraTerminalClearsBarkersDeskTrim(string prototype)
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
                maps.SetTile(grid, Vector2i.Zero, new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId));
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                var table = CEntMan.SpawnAttachedTo("CMTableWoodenFancy", pivot);
                var terminal = CEntMan.SpawnAttachedTo(prototype, pivot);
                var sprite = CEntMan.GetComponent<SpriteComponent>(terminal);
                var match = catalog.Resolve(prototype)!.Value;
                Assert.That(match.Exact, Is.True);
                var yaw = -MathF.PI / 2;
                CEntMan.System<SharedTransformSystem>().SetLocalRotation(terminal, Angle.FromDegrees(-90));
                var model = catalog.WithDirection(match, yaw)!.Value.Model;
                Assert.That(model.ID, Is.EqualTo("CMU3DCameraTerminalWest"));
                Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var key), Is.True);
                Assert.That(key, Does.StartWith("security_cam:"));
                var desk = CProtoMan.Index<CMU3DModelPrototype>("CMU3DFancyWoodTable");
                scene.BeginSheetContacts();
                scene.CollectSheetContact(table, CEntMan.GetComponent<SpriteComponent>(table), desk, pivot.Position, 0, desk.Parts);
                scene.CollectSheetContact(terminal, sprite, model, pivot.Position, yaw, parts);
                var offsets = new Dictionary<EntityUid, Vector3> { [terminal] = new(0, 0, .862f) };
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[terminal].Z, Is.EqualTo(.867f).Within(.00001f));
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }
}
