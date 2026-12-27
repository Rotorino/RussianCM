using System.Collections.Generic;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Atmos.Piping;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.SubFloor;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DGasPortTest : GameTest
{
    [TestCase("GasPort")]
    [TestCase("CMUGasPort")]
    public async Task CoveredPlateSupportsTankAndReleasesExposedLayers(string prototype)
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
                var pos = new Vector2(2.5f, 2.5f);
                var coords = new EntityCoordinates(grid.Owner, pos);
                var uid = CEntMan.SpawnAttachedTo(prototype, coords);
                var tank = CEntMan.SpawnAttachedTo("CMUCanisterOxygen", coords);
                var model = catalog.Resolve(prototype)!.Value.Model;
                var tankModel = catalog.Resolve("CMUCanisterOxygen")!.Value.Model;
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var appearance = Client.System<AppearanceSystem>();
                appearance.SetData(uid, PipeColorVisuals.Color, Color.Blue);
                appearance.SetData(uid, SubFloorVisuals.Covered, true);
                appearance.OnChangeData(uid, sprite);
                Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                Assert.That(parts, Is.SameAs(model.SpriteStates["gasCanisterPort"].Frames[0].Parts));
                var offsets = new Dictionary<EntityUid, Vector3>();
                scene.BeginSheetContacts();
                scene.CollectSheetContact(uid, sprite, model, pos, 0, model.Parts);
                scene.CollectSheetContact(tank, CEntMan.GetComponent<SpriteComponent>(tank), tankModel, pos, 0, tankModel.Parts);
                scene.PlaceSheetPiles(offsets);
                Assert.That(offsets[tank].Z, Is.EqualTo(.056f).Within(.0001f));
                appearance.SetData(uid, SubFloorVisuals.Covered, false);
                appearance.OnChangeData(uid, sprite);
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
            }
            finally
            {
                scene.BeginSheetContacts();
                CEntMan.DeleteEntity(map);
            }
        });
    }
}
