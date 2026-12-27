using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Lock.Visualizers;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Cabinet;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Lock;
using Content.Shared.Nutrition.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DFireCabinetTest : GameTest
{
    [Test]
    public async Task SorokyneAxeCabinetClearsDoorAndWindow()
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
                var tile = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                for (var y = -1; y <= 1; y++)
                    maps.SetTile(grid, new Vector2i(0,y), tile);
                var pivot = new EntityCoordinates(grid.Owner, new Vector2(.5f));
                CEntMan.SpawnAttachedTo("RMCWallStrataReinforced", pivot);
                CEntMan.SpawnAttachedTo("RMCWindowStrataReinforced", pivot.Offset(Vector2.UnitY));
                var door = CEntMan.SpawnAttachedTo("CMAirlockEngineerLockedColony", pivot.Offset(-Vector2.UnitY));
                CEntMan.System<SharedTransformSystem>().SetLocalRotation(door, Angle.FromDegrees(90));
                var cabinet = CEntMan.SpawnAttachedTo("RMCFireAxeCabinetFilled", pivot);
                var model = catalog.Resolve("RMCFireAxeCabinetFilled")!.Value.Model;
                var yaw = 0f;
                Assert.That(scene.TryResolvedWallMount(catalog,cabinet,model,ref yaw,out var inside,out _),Is.True);
                Assert.That(inside,Is.False);
                Assert.That(yaw,Is.EqualTo(MathF.PI/2).Within(.00001f));
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }

    [Test]
    public async Task AxeCabinetFollowsDoorContentsAndLockIndicator()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var sprites = Client.System<SpriteSystem>();
            var uid = CEntMan.Spawn("RMCFireAxeCabinet", MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var match = catalog.Resolve("RMCFireAxeCabinet")!.Value;
                foreach (var filled in new[] { false, true })
                foreach (var opened in new[] { false, true })
                foreach (var locked in new[] { false, true })
                {
                    appearance.SetData(uid, ItemCabinetVisuals.ContainsItem, filled);
                    appearance.SetData(uid, OpenableVisuals.Opened, opened);
                    appearance.SetData(uid, LockVisuals.Locked, locked);
                    appearance.OnChangeData(uid, sprite);
                    var selected = scene.FireCabinetPose(catalog, match, uid, sprite);
                    var suffix = opened ? "Open" : locked ? "Locked" : "Unlocked";
                    Assert.That(selected?.Model.ID,
                        Is.EqualTo("CMU3DFireCabinetAxe" + (filled ? "Filled" : "Empty") + suffix + "South"));
                }
                appearance.SetData(uid, OpenableVisuals.Opened, false);
                appearance.OnChangeData(uid, sprite);
                sprites.LayerSetColor((uid, sprite), LockVisualLayers.Lock, Color.Red);
                Assert.That(scene.FireCabinetPose(catalog, match, uid, sprite), Is.Null);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [Test]
    public async Task DoorAndContentsSelectAllAuthoredCabinetPoses()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var total = 0;
            foreach (var (prototype, family) in new[] {
                ("CMUHybrisaExtinguisherCabinetFilled", "Hybrisa"), ("RMCExtinguisherCabinetFilled", "Marine"),
                ("RMCExtinguisherCabinetAlt", "MarineAlt"), ("ExtinguisherCabinetOpen", "Station") })
            {
                var item = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
                try
                {
                    var match = catalog.Resolve(prototype)!.Value;
                    var sprite = CEntMan.GetComponent<SpriteComponent>(item);
                    foreach (var open in new[] { false, true })
                    foreach (var occupied in new[] { false, true })
                    {
                        appearance.SetData(item, OpenableVisuals.Opened, open);
                        appearance.SetData(item, ItemCabinetVisuals.ContainsItem, occupied);
                        appearance.OnChangeData(item, sprite);
                        var selected = scene.FireCabinetPose(catalog, match, item, sprite);
                        Assert.That(selected, Is.Not.Null, prototype);
                        var dirs = family == "Station" ? new[] { "South", "East", "North", "West" } : new[] { "South" };
                        for (var i = 0; i < dirs.Length; i++)
                        {
                            var target = catalog.WithDirection(selected, i * MathF.PI / 2);
                            var id = "CMU3DFireCabinet" + family + (occupied ? "Filled" : "Empty") +
                                     (open ? "Open" : "Closed") + dirs[i];
                            Assert.That(target?.Model.ID, Is.EqualTo(id));
                            total++;
                        }
                    }
                    sprites.LayerSetColor((item, sprite), OpenableVisuals.Layer, Color.Red);
                    Assert.That(scene.FireCabinetPose(catalog, match, item, sprite), Is.Null);
                    sprites.LayerSetColor((item, sprite), OpenableVisuals.Layer, Color.White);
                    sprites.LayerSetRsiState((item, sprite), ItemCabinetVisuals.Layer, "frame");
                    Assert.That(scene.FireCabinetPose(catalog, match, item, sprite), Is.Null);
                    sprites.LayerSetRsiState((item, sprite), ItemCabinetVisuals.Layer, "extinguisher");
                    var extra = sprites.AddBlankLayer((item, sprite));
                    sprites.LayerSetRsiState(extra, "frame");
                    sprites.LayerSetVisible(extra, true);
                    Assert.That(scene.FireCabinetPose(catalog, match, item, sprite), Is.Null);
                }
                finally
                {
                    CEntMan.DeleteEntity(item);
                }
            }
            Assert.That(total, Is.EqualTo(28));
        });
    }
}
